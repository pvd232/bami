"""Prepare disjoint control-cell populations and fit CNMF-02 candidate banks."""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from hashlib import sha256

import numpy as np
import torch
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.atlas import control_mask
from bami.data.control_programs import ControlProgramFitConfig, _fit_nmf_restarts
from bami.data.fast_h5ad import FastH5ADLoader
from bami.data.gene_panels import _rank_control_genes
from bami.data.qc import _qc_decisions

ATLAS_SHA256 = "3e5a63a9e892b21029bb55fca4e12517a49aad7af6c14133ca63d12cf68c6cee"
ATLAS_BYTES = 10_661_879_995


class ExpressionConfig(BuildConfig):
    """Freeze the common train/development/confirmation split and gene panel."""

    seed: int = 9
    n_genes: int = 2000
    qc_mad: float = 5.0
    span: float = 0.3
    chunk_size: int = 1024


def partition_controls(cell_ids: np.ndarray, seed: int) -> np.ndarray:
    """Assign 80/10/10% disjoint cells by a stable hash of each unique ID."""
    n = len(cell_ids)
    if n < 10 or len(np.unique(cell_ids)) != n:
        raise ValueError("Invalid control cell inventory")
    order = sorted(
        range(n), key=lambda i: sha256(f"{seed}\0{cell_ids[i]}".encode()).digest()
    )
    assignments = np.full(n, 2, dtype=np.int8)
    assignments[order[: 8 * n // 10]] = 0
    assignments[order[8 * n // 10 : 9 * n // 10]] = 1
    return assignments


@contextmanager
def open_verified_atlas(
    context: StageContext[ExpressionConfig],
) -> Iterator[FastH5ADLoader]:
    """Authenticate the pinned raw K562 bytes before opening the HDF5 loader."""
    with context.input_file("atlas").open() as stream:
        digest = sha256()
        size = 0
        print("Verifying the pinned K562 atlas.", flush=True)
        while chunk := stream.read(8 * 1024 * 1024):
            digest.update(chunk)
            size += len(chunk)
        if size != ATLAS_BYTES or digest.hexdigest() != ATLAS_SHA256:
            raise ValueError(
                "K562 atlas size or SHA-256 differs from the pinned source"
            )
        stream.seek(0)
        print(f"K562 atlas verified: {size:,} bytes.", flush=True)
        with FastH5ADLoader(stream) as atlas:
            yield atlas


@build(config=ExpressionConfig)
def prepare_cnmf_expression(context: StageContext[ExpressionConfig]) -> None:
    """Select a common 2,000-gene panel using QC-passing training controls.

    For cell i and atlas gene g, L_i = sum_g C_ig over the entire raw atlas
    gene axis, before restriction to the panel. QC bounds and gene ranking
    are calculated exclusively from the training partition. Each output
    preserves ordered cell IDs, gene IDs, atlas row/column identities,
    raw counts and full-atlas library sizes.
    """
    cfg = context.config
    exclusions = json.loads(context.input_file("gene_exclusions").read_text())
    ieg = json.loads(context.input_file("immediate_early_genes").read_text())

    with open_verified_atlas(context) as atlas:
        rows = np.flatnonzero(control_mask(atlas)).astype(np.int32)
        cells = atlas.obs_names[rows].astype(str)
        split = partition_controls(cells, cfg.seed)
        n = len(rows)
        libraries = np.empty(n, dtype=np.float64)
        detected = np.empty(n, dtype=np.float64)
        concentration = np.empty(n, dtype=np.float64)

        print(f"Measuring full-atlas QC for {n:,} non-targeting controls.", flush=True)
        offset = 0
        for chunk_rows, X in atlas.iter_X_chunks(
            row_idx=rows, chunk_size=cfg.chunk_size
        ):
            stop = offset + len(chunk_rows)
            if not np.array_equal(chunk_rows, rows[offset:stop]):
                raise ValueError("Control row order changed")
            if not np.isfinite(X).all() or np.any(X < 0) or np.any(X != np.floor(X)):
                raise ValueError("Raw counts must be finite nonnegative integers")
            L = X.sum(axis=1, dtype=np.float64)
            if np.any(L <= 0) or np.any(L >= 2**53):
                raise ValueError("Invalid full-atlas count total")
            libraries[offset:stop] = L
            detected[offset:stop] = np.count_nonzero(X, axis=1)
            top = min(20, X.shape[1])
            X.partition(X.shape[1] - top, axis=1)
            concentration[offset:stop] = (
                100.0 * X[:, -top:].sum(axis=1, dtype=np.float64) / L
            )
            offset = stop
            print(f"QC measurements: {offset:,}/{n:,}.", flush=True)
        if offset != n:
            raise ValueError("Incomplete control inventory")

        passed, bounds = _qc_decisions(
            {
                "log1p_library": np.log1p(libraries),
                "log1p_detected_genes": np.log1p(detected),
                "top20_count_percent": concentration,
            },
            split == 0,
            cfg.qc_mad,
        )
        symbols = np.char.upper(atlas.read_var_column("gene_name").astype(str))
        excluded = np.isin(symbols, exclusions["symbols"] + ieg["symbols"])
        for prefix in exclusions["prefixes"]:
            excluded |= np.char.startswith(symbols, prefix)
        if "chr" in atlas.var_keys:
            chromosomes = np.asarray(
                [str(v).casefold() for v in atlas.read_var_column("chr")]
            )
            excluded |= np.isin(chromosomes, exclusions["chromosomes"])
        eligible = np.flatnonzero(~excluded).astype(np.int32)
        train = passed & (split == 0)
        if train.sum() < 2 or eligible.size < cfg.n_genes:
            raise ValueError("Insufficient training controls or eligible genes")
        print(
            f"Ranking {eligible.size:,} genes on {train.sum():,} training controls.",
            flush=True,
        )
        counts = atlas.read_X_rows_cols(row_idx=rows[train], col_idx=eligible)
        positions = _rank_control_genes(counts, cfg.n_genes, cfg.span)
        del counts
        columns = eligible[positions]
        genes = atlas.var_names[columns].astype(str)
        if len(genes) != cfg.n_genes or len(np.unique(genes)) != cfg.n_genes:
            raise ValueError("Invalid common panel")

        for label, name in enumerate(("train", "development", "confirmation")):
            selected = passed & (split == label)
            if not selected.any():
                raise ValueError(f"Empty {name} partition")
            X = atlas.read_X_rows_cols(row_idx=rows[selected], col_idx=columns)
            with context.outputs[name].open("wb") as output:
                np.savez(
                    output,
                    counts=X,
                    library_sizes=libraries[selected],
                    cell_ids=cells[selected],
                    gene_ids=genes,
                    atlas_rows=rows[selected],
                    gene_columns=columns,
                )
            print(f"Saved {name}: {X.shape}.", flush=True)
            del X

    context.outputs["manifest"].write_text(
        json.dumps(
            {
                "seed": cfg.seed,
                "atlas_sha256": ATLAS_SHA256,
                "atlas_bytes": ATLAS_BYTES,
                "qc_bounds": bounds,
                "cell_ids": cells.tolist(),
                "partitions": split.tolist(),
                "qc_passed": passed.tolist(),
                "gene_ids": genes.tolist(),
                "gene_columns": columns.tolist(),
            },
            indent=2,
            allow_nan=False,
        )
    )


class RepresentationConfig(ControlProgramFitConfig):
    """Freeze all NMF settings except the three binary expression factors."""

    library_normalize: bool
    log1p: bool
    variance_scale: bool
    seed: int = 9
    program_regularization: float = 0.0
    cell_weight_regularization: float = 0.0

    @property
    def arm(self) -> str:
        """Canonical ordered factorial identity."""
        return f"l{int(self.library_normalize)}g{int(self.log1p)}s{int(self.variance_scale)}"


@torch.no_grad()
def transform_expression(
    counts: torch.Tensor,
    library_sizes: torch.Tensor,
    config: RepresentationConfig,
    training_sd: torch.Tensor | None = None,
    *,
    consume_counts: bool = False,
) -> tuple[torch.Tensor, torch.Tensor]:
    r"""Transform counts with the same panel and held-out training statistics.

    B_ij = 10000 C_ij/L_i if l=1, else C_ij.
    Y_ij = ln(1+B_ij) if g=1, else B_ij.
    sigma_j = sqrt((1/n) sum_i (Y_ij-mean_i Y_ij)^2).
    X_ij = Y_ij/sigma_j if s=1, else Y_ij.

    SD uses training population variance (correction=0), binary64
    accumulation and a binary32 divisor. The mean is preserved. When the
    caller owns a disposable CUDA buffer, consume_counts reuses that
    allocation without changing the operation sequence.
    """
    X = counts if consume_counts else counts.clone()
    if config.library_normalize:
        X.mul_((10_000.0 / library_sizes).to(X.dtype)[:, None])
    if config.log1p:
        X.log1p_()
    sigma = (
        torch.std(X.to(torch.float64), dim=0, correction=0)
        if training_sd is None
        else training_sd
    )
    if not torch.isfinite(sigma).all().item() or (sigma <= 0).any().item():
        raise ValueError("Common panel contains invalid training variance")
    if config.variance_scale:
        divisor = sigma.to(X.dtype)
        if (divisor <= 0).any().item() or not torch.isfinite(divisor).all().item():
            raise ValueError("Training SD exceeds binary32 range")
        X.div_(divisor)
    if not torch.isfinite(X).all().item() or (X < 0).any().item():
        raise ValueError("Invalid nonnegative NMF input")
    return X, sigma


def read_expression[C: ControlProgramFitConfig](
    context: StageContext[C],
    name: str,
) -> tuple[torch.Tensor, torch.Tensor, np.ndarray, np.ndarray]:
    """Transfer a declared count partition to CUDA and preserve ordered axes."""
    with (
        context.input_file(name).open() as stream,
        np.load(stream, allow_pickle=False) as a,
    ):
        counts = torch.from_numpy(a["counts"]).to("cuda", dtype=torch.float32)
        libraries = torch.from_numpy(a["library_sizes"]).to("cuda", dtype=torch.float64)
        cells = a["cell_ids"]
        genes = a["gene_ids"]
    return counts, libraries, cells, genes


@build(config=RepresentationConfig)
def fit_representation(context: StageContext[RepresentationConfig]) -> None:
    r"""Fit an unregularized paired bank with existing GPU NMF updates.

    For each r=0,...,11, fit W_r (n by 30) and H_r (30 by 2000)
    against X (n by 2000), using 1/2 ||X-W_r H_r||_F^2 and
    unchanged solver bounds. Preserve original H rows and their L2-normalized
    binary32 values, training SD, restart RMSE, iterations and saturation.
    """
    cfg = context.config
    if (cfg.n_restarts, cfg.n_programs, cfg.max_iterations) != (12, 30, 500):
        raise ValueError("CNMF-02 fixes R=12, K=30 and 500 updates")
    if cfg.program_regularization != 0 or cfg.cell_weight_regularization != 0:
        raise ValueError("CNMF-02 isolates representation with zero penalty")
    C, L, cells, genes = read_expression(context, "train")
    print(f"{cfg.arm}: transforming {tuple(C.shape)} on CUDA.", flush=True)
    X, sigma = transform_expression(C, L, cfg, consume_counts=True)
    del C, L
    torch.manual_seed(cfg.seed)
    rng_digest = sha256(
        torch.cuda.get_rng_state(X.device).cpu().numpy().tobytes()
    ).hexdigest()
    print(
        f"{cfg.arm}: 12 paired NMF restarts, 30 programs, 500-update budget.",
        flush=True,
    )
    H, W, rmse, iterations = _fit_nmf_restarts(X, cfg)
    torch.cuda.synchronize()
    print(
        f"{cfg.arm}: {iterations} updates, mean RMSE {rmse.mean().item():.8g}.",
        flush=True,
    )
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
    normalized = np.ascontiguousarray(programs / lengths, dtype=np.float32)
    with context.outputs["candidates"].open("wb") as output:
        np.savez(
            output,
            arm=cfg.arm,
            programs=normalized,
            unnormalized_programs=programs,
            program_norms=lengths,
            cell_ids=cells,
            gene_ids=genes,
            training_sd=sigma.cpu().numpy(),
            restart_rmse=rmse.cpu().numpy(),
            iterations=iterations,
            seed=cfg.seed,
            initial_rng_sha256=rng_digest,
            **bounds,
        )
    print(f"{cfg.arm}: saved all 360 candidates.", flush=True)
