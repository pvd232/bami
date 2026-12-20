"""CNMF-03 training-only nuisance measurements and paired candidate fits."""

from hashlib import sha256
from typing import BinaryIO, Literal

import numpy as np
import torch
from pydantic import TypeAdapter
from typing_extensions import TypedDict
from viper.stages import StageContext, build

from bami.data.cnmf_background import (
    fit_learned_background,
    fit_poisson_rates,
    poisson_pearson_residuals,
    signed_feature_axis,
    split_signed_residuals,
)
from bami.data.cnmf_representation import (
    ExpressionConfig,
    RepresentationConfig,
    open_verified_atlas,
    transform_expression,
)
from bami.data.control_nuisance import IEG
from bami.data.control_programs import _fit_nmf_restarts, _regress_control_expression
from bami.data.fast_h5ad import FastH5ADLoader

TRAIN_SHA256 = "957eb247d50a66f776549d6c1a4fd6c64ff8ff8cfa7b57ce8f199320b9dd3ee3"
DEVELOPMENT_SHA256 = "9b3e35555b0ca93e46c9fdf65b71c75012197346d07f8730c469d277fa7473c7"
IEG_SHA256 = "bad8747ab6090c13eaa53175b4f43c0260d4131a2363123067696634895398bc"

type Treatment = Literal[
    "remove_shift",
    "remove_clip",
    "preserve_shift",
    "preserve_clip",
    "intercept_clip",
    "poisson_clip",
    "signed_channels",
    "learned_background",
]


class BackgroundCandidateFields(TypedDict, total=False, closed=True):
    """Optional representation-specific provenance in a candidate archive."""

    poisson_rates: np.ndarray
    feature_ids: np.ndarray
    backgrounds: np.ndarray
    restart_rmse_history: np.ndarray
    history_iterations: np.ndarray
    factor_input_entries: int


def authenticate(stream: BinaryIO, digest: str) -> None:
    """Check the full content digest and rewind for the actual consumer."""
    observed = sha256()
    while chunk := stream.read(8 * 1024 * 1024):
        observed.update(chunk)
    if observed.hexdigest() != digest:
        raise ValueError("Unexpected input content")
    stream.seek(0)


def read_partition(
    context: StageContext[ExpressionConfig], name: str, digest: str
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Recover exactly the preparation's cell rows and full-axis libraries."""
    with context.input_file(name).open() as stream:
        authenticate(stream, digest)
        with np.load(stream, allow_pickle=False) as archive:
            cells = archive["cell_ids"]
            genes = archive["gene_ids"]
            rows = archive["atlas_rows"]
            libraries = archive["library_sizes"]
    if (
        len(np.unique(cells)) != len(cells)
        or len(np.unique(rows)) != len(rows)
        or len(np.unique(genes)) != 2000
        or not np.isfinite(libraries).all()
        or np.any(libraries <= 0)
    ):
        raise ValueError("Invalid preparation axes or libraries")
    return cells, genes, rows, libraries


def nuisance_values(
    atlas: FastH5ADLoader,
    cells: np.ndarray,
    rows: np.ndarray,
    libraries: np.ndarray,
    columns: np.ndarray,
) -> np.ndarray:
    """Return mitochondrial percent and mean normalized-log IEG expression.

    The IEG reduction uses the same binary32 scaling and log1p sequence as
    NormalizeLog1p, with full-atlas library sizes from the shared preparation.
    """
    if not np.array_equal(atlas.obs_names[rows], cells):
        raise ValueError("Atlas and prepared cell identities differ")
    mito = np.asarray(atlas.read_obs_column("mitopercent")[rows], dtype=np.float64)
    expression = atlas.read_X_rows_cols(row_idx=rows, col_idx=columns).astype(
        np.float32, copy=False
    )
    if not np.isfinite(expression).all() or np.any(expression < 0):
        raise ValueError("Invalid IEG counts")
    expression *= (10000.0 / libraries).astype(np.float32)[:, None]
    np.log1p(expression, out=expression)
    return np.column_stack((mito, expression.mean(axis=1, dtype=np.float64)))


def resolve_ieg(
    atlas: FastH5ADLoader, symbols: list[str]
) -> tuple[np.ndarray, list[str], list[str]]:
    """Resolve the frozen IEG panel without silently accepting duplicate symbols."""
    if len(set(symbols)) != len(symbols):
        raise ValueError("IEG symbols must be unique")
    atlas_symbols = atlas.read_var_column("gene_name").astype(str)
    indices: list[int] = []
    present: list[str] = []
    missing: list[str] = []
    for symbol in symbols:
        matches = np.flatnonzero(atlas_symbols == symbol)
        if len(matches) > 1:
            raise ValueError(f"Ambiguous IEG symbol: {symbol}")
        if len(matches) == 1:
            indices.append(int(matches[0]))
            present.append(symbol)
        else:
            missing.append(symbol)
    if not indices:
        raise ValueError("Empty IEG inventory")
    return np.asarray(indices, dtype=np.int32), present, missing


def read_raw_nuisance(
    context: StageContext[ExpressionConfig],
    name: str,
    digest: str,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Read one authenticated partition and its frozen atlas-measurement definition."""
    cells, genes, rows, libraries = read_partition(context, name, digest)
    with context.input_file("immediate_early_genes").open() as stream:
        authenticate(stream, IEG_SHA256)
        symbols = TypeAdapter(IEG).validate_json(stream.read())["symbols"]
    with open_verified_atlas(context) as atlas:
        columns, present, missing = resolve_ieg(atlas, symbols)
        print(f"Measuring {len(present)} IEG genes for {name}.", flush=True)
        raw = nuisance_values(atlas, cells, rows, libraries, columns)
        ieg_gene_ids = atlas.var_names[columns]
    if not np.isfinite(raw).all():
        raise ValueError("Nonfinite nuisance measurements")
    return cells, genes, raw, np.asarray(present), np.asarray(missing), ieg_gene_ids


def save_nuisance(
    context: StageContext[ExpressionConfig],
    name: str,
    cells: np.ndarray,
    genes: np.ndarray,
    raw: np.ndarray,
    means: np.ndarray,
    stds: np.ndarray,
    present: np.ndarray,
    missing: np.ndarray,
    ieg_gene_ids: np.ndarray,
) -> None:
    """Apply frozen training moments and persist ordered covariate identities."""
    if np.any(stds <= 0) or not np.isfinite(stds).all():
        raise ValueError("Invalid training nuisance variance")
    standardized = ((raw - means) / stds).astype(np.float32)
    if not np.isfinite(standardized).all():
        raise ValueError("Nonfinite standardized nuisance measurements")
    with context.outputs[name].open("wb") as stream:
        np.savez(
            stream,
            cell_ids=cells,
            gene_ids=genes,
            raw=raw,
            standardized=standardized,
            means=means,
            stds=stds,
            names=np.asarray(["mito_percent", "ieg_score"]),
            ieg_symbols=present,
            missing_ieg_symbols=missing,
            ieg_gene_ids=ieg_gene_ids,
        )
    print(f"Saved {name}: {len(cells):,} cells.", flush=True)


@build(config=ExpressionConfig)
def prepare_nuisance(context: StageContext[ExpressionConfig]) -> None:
    """Fit raw covariate mean and population SD on training cells alone."""
    cells, genes, raw, present, missing, ieg_gene_ids = read_raw_nuisance(
        context, "train", TRAIN_SHA256
    )
    save_nuisance(
        context,
        "train_nuisance",
        cells,
        genes,
        raw,
        raw.mean(axis=0),
        raw.std(axis=0, ddof=0),
        present,
        missing,
        ieg_gene_ids,
    )


@build(config=ExpressionConfig)
def prepare_development_nuisance(context: StageContext[ExpressionConfig]) -> None:
    """Apply the separate training artifact to the disjoint development cells."""
    cells, genes, raw, present, missing, ieg_gene_ids = read_raw_nuisance(
        context, "development", DEVELOPMENT_SHA256
    )
    with (
        context.input_file("train_nuisance").open() as stream,
        np.load(stream, allow_pickle=False) as train,
    ):
        if (
            np.intersect1d(cells, train["cell_ids"]).size
            or not np.array_equal(genes, train["gene_ids"])
            or not np.array_equal(ieg_gene_ids, train["ieg_gene_ids"])
            or not np.array_equal(present, train["ieg_symbols"])
            or not np.array_equal(missing, train["missing_ieg_symbols"])
        ):
            raise ValueError("Development and training measurement axes differ")
        means = train["means"]
        stds = train["stds"]
    save_nuisance(
        context,
        "development_nuisance",
        cells,
        genes,
        raw,
        means,
        stds,
        present,
        missing,
        ieg_gene_ids,
    )


def read_training_expression[C: RepresentationConfig](
    context: StageContext[C],
) -> tuple[torch.Tensor, torch.Tensor, np.ndarray, np.ndarray]:
    """Authenticate counts and transfer the paired training panel to CUDA once."""
    with context.input_file("train").open() as stream:
        authenticate(stream, TRAIN_SHA256)
        with np.load(stream, allow_pickle=False) as archive:
            counts = torch.from_numpy(archive["counts"]).to("cuda", dtype=torch.float32)
            libraries = torch.from_numpy(archive["library_sizes"]).to(
                "cuda", dtype=torch.float64
            )
            cells = archive["cell_ids"]
            genes = archive["gene_ids"]
    return counts, libraries, cells, genes


class CoefficientConfig(RepresentationConfig):
    """Identify the original untreated bank used for paired provenance."""

    untreated_sha256: str


class NuisanceFitConfig(CoefficientConfig):
    """Choose one of the adjusted arms in a representation block."""

    treatment: Treatment


@build(config=CoefficientConfig)
def fit_nuisance_coefficients(context: StageContext[CoefficientConfig]) -> None:
    """Fit one Gram-pseudoinverse coefficient matrix on the training partition."""
    cfg = context.config
    C, L, cells, genes = read_training_expression(context)
    Z, sigma = transform_expression(C, L, cfg, consume_counts=True)
    del C, L
    with context.input_file("untreated").open() as stream:
        authenticate(stream, cfg.untreated_sha256)
        with np.load(stream, allow_pickle=False) as archive:
            if (
                not np.array_equal(archive["cell_ids"], cells)
                or not np.array_equal(archive["gene_ids"], genes)
                or str(archive["arm"].item()) != cfg.arm
                or not np.array_equal(archive["training_sd"], sigma.cpu().numpy())
            ):
                raise ValueError(
                    "Untreated bank does not match the paired representation"
                )
            rng_digest = str(archive["initial_rng_sha256"].item())

    with (
        context.input_file("train_nuisance").open() as stream,
        np.load(stream, allow_pickle=False) as archive,
    ):
        if not np.array_equal(archive["cell_ids"], cells):
            raise ValueError("Nuisance cell order differs")
        Q = torch.from_numpy(archive["standardized"]).to(Z.device)
    if Q.shape != (len(cells), 2) or Q.dtype != Z.dtype:
        raise ValueError("Unexpected nuisance design")

    residual, coefficients = _regress_control_expression(Z, Q)
    preserve = Z - Q @ coefficients[1:]
    offsets = torch.stack(
        ((-residual.amin(dim=0)).clamp_min(0), (-preserve.amin(dim=0)).clamp_min(0))
    )
    design = torch.cat((torch.ones_like(Q[:, :1]), Q), dim=1)
    design64 = design.to(torch.float64)
    residual64 = residual.to(torch.float64)
    normal_equation_error = (design64.T @ residual64).abs().max().item()
    scale = (design64.abs().T @ Z.to(torch.float64).abs()).max().item()
    relative_error = normal_equation_error / max(1.0, scale)
    if not torch.isfinite(coefficients).all().item() or relative_error > 1e-4:
        raise ValueError(f"Invalid normal-equation residual: {relative_error}")
    print(
        f"{cfg.arm}: relative normal-equation residual {relative_error:.8g}.",
        flush=True,
    )

    with context.outputs["coefficients"].open("wb") as stream:
        np.savez(
            stream,
            arm=cfg.arm,
            cell_ids=cells,
            gene_ids=genes,
            training_sd=sigma.cpu().numpy(),
            untreated_sha256=cfg.untreated_sha256,
            initial_rng_sha256=rng_digest,
            coefficients=coefficients.cpu().numpy(),
            offsets=offsets.cpu().numpy(),
            nuisance=Q.cpu().numpy(),
            relative_normal_equation_error=relative_error,
        )


def treatment_input(
    Z: torch.Tensor,
    Q: torch.Tensor,
    coefficients: torch.Tensor,
    offsets: torch.Tensor,
    treatment: Treatment,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Apply the shared coefficient fit and frozen offset or zero projection."""
    if treatment == "poisson_clip":
        raise ValueError("Poisson residuals require original counts and exposure")
    if treatment == "learned_background":
        return Z, Z
    if treatment == "signed_channels":
        adjusted = Z - coefficients[0]
        return adjusted, split_signed_residuals(adjusted)
    if treatment == "intercept_clip":
        # Isolate the fitted baseline from the two centered nuisance slopes.
        adjusted = Z - coefficients[0]
        return adjusted, adjusted.clamp_min(0)
    if treatment.startswith("remove"):
        design = torch.cat((torch.ones_like(Q[:, :1]), Q), dim=1)
        adjusted = Z - design @ coefficients
        offset = offsets[0]
    else:
        adjusted = Z - Q @ coefficients[1:]
        offset = offsets[1]
    if treatment.endswith("shift"):
        transformed = adjusted + offset
    else:
        transformed = adjusted.clamp_min(0)
    if not torch.isfinite(transformed).all().item():
        raise ValueError("Nonfinite transformed expression")
    return adjusted, transformed


@build(config=NuisanceFitConfig)
def fit_nuisance_arm(context: StageContext[NuisanceFitConfig]) -> None:
    """Fit the unchanged GPU NMF solver on one paired nuisance treatment."""
    cfg = context.config
    if (cfg.n_restarts, cfg.n_programs, cfg.max_iterations) != (12, 30, 500):
        raise ValueError("CNMF-03 fixes R=12, K=30 and 500 updates")
    if cfg.program_regularization != 0 or cfg.cell_weight_regularization != 0:
        raise ValueError("CNMF-03 isolates nuisance treatment with zero penalties")

    C, L, cells, genes = read_training_expression(context)
    poisson: tuple[torch.Tensor, torch.Tensor] | None = None
    if cfg.treatment == "poisson_clip":
        rates = fit_poisson_rates(C, L)
        poisson = (rates, poisson_pearson_residuals(C, L, rates))
    Z, sigma = transform_expression(C, L, cfg, consume_counts=True)
    del C, L
    with (
        context.input_file("coefficients").open() as stream,
        np.load(stream, allow_pickle=False) as archive,
    ):
        if (
            str(archive["arm"].item()) != cfg.arm
            or str(archive["untreated_sha256"].item()) != cfg.untreated_sha256
            or not np.array_equal(archive["cell_ids"], cells)
            or not np.array_equal(archive["gene_ids"], genes)
            or not np.array_equal(archive["training_sd"], sigma.cpu().numpy())
        ):
            raise ValueError("Coefficient artifact differs from paired fit")
        Q = torch.from_numpy(archive["nuisance"]).to(Z.device)
        B = torch.from_numpy(archive["coefficients"]).to(Z.device)
        offsets = torch.from_numpy(archive["offsets"]).to(Z.device)
        expected_rng = str(archive["initial_rng_sha256"].item())

    extra: BackgroundCandidateFields = {}
    if poisson is not None:
        rates, adjusted = poisson
        X = adjusted.clamp_min(0)
        extra["poisson_rates"] = rates.cpu().numpy()
        del poisson
    else:
        adjusted, X = treatment_input(Z, Q, B, offsets, cfg.treatment)
    if cfg.treatment == "signed_channels":
        extra["feature_ids"] = signed_feature_axis(genes)
        extra["factor_input_entries"] = X.numel()
    expression_entries = adjusted.numel()
    negative_count = int((adjusted < 0).sum().item())
    negative_mass = float((-adjusted).clamp_min(0).sum(dtype=torch.float64).item())
    total_mass = float(Z.sum(dtype=torch.float64).item())
    if total_mass <= 0 or (X < 0).any().item():
        raise ValueError("Invalid nonnegative training coordinates")
    print(
        f"{cfg.arm}/{cfg.treatment}: {negative_count:,}/{expression_entries:,} negative "
        f"before projection; negative mass fraction {negative_mass / total_mass:.8g}.",
        flush=True,
    )
    del Z, adjusted

    torch.manual_seed(cfg.seed)
    rng_digest = sha256(
        torch.cuda.get_rng_state(X.device).cpu().numpy().tobytes()
    ).hexdigest()
    if rng_digest != expected_rng:
        raise ValueError("Paired CUDA RNG identity changed")
    print(f"{cfg.arm}/{cfg.treatment}: fitting 12 paired restarts.", flush=True)
    if cfg.treatment == "learned_background":
        fitted = fit_learned_background(X, cfg)
        H, W, rmse, iterations = (
            fitted.programs,
            fitted.usage,
            fitted.rmse,
            fitted.iterations,
        )
        extra["backgrounds"] = fitted.backgrounds.cpu().numpy()
        extra["restart_rmse_history"] = fitted.history.cpu().numpy()
        extra["history_iterations"] = np.asarray(
            fitted.history_iterations, dtype=np.int32
        )
    else:
        H, W, rmse, iterations = _fit_nmf_restarts(X, cfg)
    torch.cuda.synchronize()
    bounds = {
        "h_lower": int((H <= cfg.epsilon).sum().item()),
        "h_upper": int((H >= cfg.max_factor_value).sum().item()),
        "w_lower": int((W <= cfg.epsilon).sum().item()),
        "w_upper": int((W >= cfg.max_factor_value).sum().item()),
        "h_count": H.numel(),
        "w_count": W.numel(),
    }
    del W
    programs = H.detach().cpu().numpy()
    lengths = np.linalg.norm(programs, axis=2, keepdims=True)
    if np.any(lengths <= 0) or not np.isfinite(lengths).all():
        raise ValueError("Invalid candidate norms")
    with context.outputs["candidates"].open("wb") as stream:
        np.savez(
            stream,
            arm=cfg.arm,
            treatment=cfg.treatment,
            programs=np.ascontiguousarray(programs / lengths, dtype=np.float32),
            unnormalized_programs=programs,
            program_norms=lengths,
            cell_ids=cells,
            gene_ids=genes,
            training_sd=sigma.cpu().numpy(),
            restart_rmse=rmse.cpu().numpy(),
            iterations=iterations,
            seed=cfg.seed,
            initial_rng_sha256=rng_digest,
            untreated_sha256=cfg.untreated_sha256,
            negative_count=negative_count,
            negative_mass=negative_mass,
            untreated_total_mass=total_mass,
            expression_entries=expression_entries,
            **bounds,
            **extra,
        )
    print(f"{cfg.arm}/{cfg.treatment}: saved all 360 candidates.", flush=True)
