"""Measure nuisance-adjusted banks on the frozen common development target."""

import json
from hashlib import sha256
from io import BytesIO
from typing import cast

import numpy as np
import torch
from viper.config import DiagnosticConfig
from viper.stages import StageContext, diagnostic

from bami.data.cnmf_background import fit_poisson_rates, poisson_pearson_residuals
from bami.data.cnmf_nuisance import (
    DEVELOPMENT_SHA256,
    TRAIN_SHA256,
    Treatment,
    treatment_input,
)
from bami.data.cnmf_representation import RepresentationConfig, transform_expression
from bami.diagnostics.cnmf_bank_scores import POLICIES
from bami.diagnostics.cnmf_secondary_scores import (
    RIDGE,
    decode_bank,
    exact_rmse,
    read_partition,
    ridge_prediction,
)


def read_archive(
    context: StageContext[DiagnosticConfig], name: str
) -> tuple[dict[str, np.ndarray], str]:
    """Decode a small VIPER-captured input and retain its byte identity."""
    raw = context.input_file(name).read_bytes()
    with np.load(BytesIO(raw), allow_pickle=False) as archive:
        return {key: archive[key] for key in archive.files}, sha256(raw).hexdigest()


def association(expression: torch.Tensor, nuisance: torch.Tensor) -> dict[str, object]:
    """Describe mean absolute Pearson association over nonconstant gene-covariate pairs.

    Center columns before reducing in binary64. The two covariate-specific
    denominators preserve the eligible population; this diagnostic is descriptive.
    """
    x = expression.to(torch.float64)
    q = nuisance.to(torch.float64)
    x = x - x.mean(dim=0)
    q = q - q.mean(dim=0)
    denominator = (
        torch.linalg.vector_norm(x, dim=0)[:, None]
        * torch.linalg.vector_norm(q, dim=0)[None, :]
    )
    valid = denominator > 0
    numerator = (x.T @ q).abs()
    correlations = torch.where(valid, numerator / denominator, 0.0)
    counts = valid.sum(dim=0).cpu().tolist()
    sums = correlations.sum(dim=0).cpu().tolist()
    return {
        "eligible": counts,
        "mean_abs_by_covariate": [
            s / n if n else None for s, n in zip(sums, counts, strict=True)
        ],
        "mean_abs": sum(sums) / sum(counts) if sum(counts) else None,
    }


def negative_summary(
    matrix: torch.Tensor, untreated: torch.Tensor
) -> dict[str, float | int]:
    """Describe pre-projection negative mass, normalized by untreated expression."""
    total = float(untreated.sum(dtype=torch.float64).item())
    if total <= 0:
        raise ValueError("Untreated expression has no positive total mass")
    count = int((matrix < 0).sum().item())
    mass = float((-matrix).clamp_min(0).sum(dtype=torch.float64).item())
    return {
        "count": count,
        "fraction": count / matrix.numel(),
        "mass_ratio": mass / total,
    }


@diagnostic(config=DiagnosticConfig)
def score_adjusted_fidelity(context: StageContext[DiagnosticConfig]) -> None:
    """Apply the exact training-only nuisance fit before fixed-basis usage inference.

    Development uses the producer's standard deviation, nuisance coefficients,
    and shift offsets. Any remaining negative development coordinates are clipped.
    The ridge decoder predicts the same untreated normalized-log target as CNMF-02;
    the independent Lean checker certifies each common-target residual mean.
    """
    candidates, bank, digest, fit_digest = decode_bank(context)
    treatment_name = str(candidates["treatment"].item())
    if treatment_name not in (
        "remove_shift",
        "remove_clip",
        "preserve_shift",
        "preserve_clip",
        "intercept_clip",
        "poisson_clip",
        "signed_channels",
        "learned_background",
    ):
        raise ValueError("Unexpected nuisance treatment")
    treatment = cast(Treatment, treatment_name)
    arm = str(candidates["arm"].item())
    x, l, train_cells, genes = read_partition(context, "train", TRAIN_SHA256)
    d, dl, dev_cells, dev_genes = read_partition(
        context, "development", DEVELOPMENT_SHA256
    )
    coefficient, coefficient_digest = read_archive(context, "coefficients")
    train_nuisance, train_nuisance_digest = read_archive(context, "train_nuisance")
    dev_nuisance, dev_nuisance_digest = read_archive(context, "development_nuisance")
    if (
        not np.array_equal(train_cells, candidates["cell_ids"])
        or not np.array_equal(genes, candidates["gene_ids"])
        or not np.array_equal(genes, dev_genes)
        or np.intersect1d(train_cells, dev_cells).size
        or not np.array_equal(train_cells, coefficient["cell_ids"])
        or not np.array_equal(genes, coefficient["gene_ids"])
        or str(coefficient["arm"].item()) != arm
        or str(coefficient["untreated_sha256"].item())
        != str(candidates["untreated_sha256"].item())
        or not np.array_equal(train_cells, train_nuisance["cell_ids"])
        or not np.array_equal(dev_cells, dev_nuisance["cell_ids"])
        or not np.array_equal(genes, train_nuisance["gene_ids"])
        or not np.array_equal(genes, dev_nuisance["gene_ids"])
        or not np.array_equal(coefficient["nuisance"], train_nuisance["standardized"])
        or not np.array_equal(train_nuisance["means"], dev_nuisance["means"])
        or not np.array_equal(train_nuisance["stds"], dev_nuisance["stds"])
    ):
        raise ValueError("Nuisance, expression, and candidate axes/identities disagree")

    cfg = RepresentationConfig(
        library_normalize=arm[1] == "1",
        log1p=arm[3] == "1",
        variance_scale=arm[5] == "1",
        n_restarts=12,
        n_programs=30,
        max_iterations=500,
    )
    target_cfg = RepresentationConfig(
        library_normalize=True, log1p=True, variance_scale=False
    )
    target_train, target_sd = transform_expression(x, l, target_cfg)
    target_dev, _ = transform_expression(d, dl, target_cfg, training_sd=target_sd)
    poisson: tuple[torch.Tensor, torch.Tensor] | None = None
    if treatment == "poisson_clip":
        rates = fit_poisson_rates(x, l)
        if not np.array_equal(rates.cpu().numpy(), candidates["poisson_rates"]):
            raise ValueError("Poisson rate differs from the fitted training rate")
        poisson = (
            poisson_pearson_residuals(x, l, rates),
            poisson_pearson_residuals(d, dl, rates),
        )
    train_raw, sd = transform_expression(x, l, cfg, consume_counts=True)
    if not np.array_equal(
        sd.cpu().numpy(), candidates["training_sd"]
    ) or not np.array_equal(candidates["training_sd"], coefficient["training_sd"]):
        raise ValueError("Training SD differs from producer")
    dev_raw, _ = transform_expression(d, dl, cfg, training_sd=sd, consume_counts=True)
    q_train = torch.from_numpy(train_nuisance["standardized"]).to(train_raw.device)
    q_dev = torch.from_numpy(dev_nuisance["standardized"]).to(dev_raw.device)
    b = torch.from_numpy(coefficient["coefficients"]).to(train_raw.device)
    offsets = torch.from_numpy(coefficient["offsets"]).to(train_raw.device)
    if poisson is not None:
        train_adjusted, dev_adjusted = poisson
        train = train_adjusted.clamp_min(0)
        development = dev_adjusted.clamp_min(0)
        del poisson
    else:
        train_adjusted, train = treatment_input(
            train_raw, q_train, b, offsets, treatment
        )
        dev_adjusted, development = treatment_input(
            dev_raw, q_dev, b, offsets, treatment
        )
    train_negative = negative_summary(train_adjusted, train_raw)
    if (
        train_negative["count"] != int(candidates["negative_count"].item())
        or (train < 0).any().item()
    ):
        raise ValueError("Training preprocessing differs from the producer")
    if treatment.endswith("shift"):
        final_projection = negative_summary(development, dev_raw)
        development = development.clamp_min(0)
    else:
        final_projection = {"count": 0, "fraction": 0.0, "mass_ratio": 0.0}
    background: np.ndarray | None = None
    if treatment == "learned_background":
        backgrounds = candidates["backgrounds"]
        if (
            backgrounds.shape != (12, len(genes))
            or not np.isfinite(backgrounds).all()
            or np.any(backgrounds < 0)
        ):
            raise ValueError("Invalid training restart background inventory")
        background = np.ascontiguousarray(
            np.median(backgrounds, axis=0), dtype=np.float32
        )
    diagnostics: dict[str, object] = {
        "train_negative": train_negative,
        "train_zero_fraction": float((train == 0).sum().item()) / train.numel(),
        "development_zero_fraction": float((development == 0).sum().item())
        / development.numel(),
        "train_transformed_to_101_mass_ratio": float(
            train.sum(dtype=torch.float64).item()
            / train_raw.sum(dtype=torch.float64).item()
        ),
        "development_transformed_to_101_mass_ratio": float(
            development.sum(dtype=torch.float64).item()
            / dev_raw.sum(dtype=torch.float64).item()
        ),
        "expression_units": "Poisson Pearson residual"
        if treatment == "poisson_clip"
        else "101 transformed expression",
        "development_negative": negative_summary(dev_adjusted, dev_raw),
        "development_final_projection": final_projection,
        "train_untreated_association": association(train_raw, q_train),
        "train_adjusted_association": association(train, q_train),
        "development_untreated_association": association(dev_raw, q_dev),
        "development_adjusted_association": association(development, q_dev),
    }
    if treatment == "signed_channels":
        width = len(genes)
        diagnostics["expression_units"] = (
            "paired positive/negative 101 residual channels"
        )
        diagnostics["train_positive_association"] = association(
            train[:, :width], q_train
        )
        diagnostics["train_negative_association"] = association(
            train[:, width:], q_train
        )
        diagnostics["train_signed_association"] = association(train_adjusted, q_train)
        diagnostics["development_positive_association"] = association(
            development[:, :width], q_dev
        )
        diagnostics["development_negative_association"] = association(
            development[:, width:], q_dev
        )
        diagnostics["development_signed_association"] = association(dev_adjusted, q_dev)
    if background is not None:
        diagnostics["background_aggregation"] = (
            "coordinate-wise median of 12 training restarts"
        )
        diagnostics["background_mass_ratio"] = float(
            len(train)
            * background.sum(dtype=np.float64)
            / train_raw.sum(dtype=torch.float64).item()
        )
        diagnostics["association_quantity"] = (
            "original input expression; background is constant over cells"
        )
    del train_raw, train_adjusted, dev_raw, dev_adjusted, x, d
    target = np.ascontiguousarray(target_dev.cpu().numpy())
    report: dict[str, object] = {}
    predictions: dict[str, np.ndarray] = {
        "target": target,
        "cell_ids": dev_cells,
        "gene_ids": genes,
    }
    if background is not None:
        predictions["background"] = background
    for policy in POLICIES:
        centers = bank[f"{policy}_centers"]
        covered = np.flatnonzero(10 * bank[f"{policy}_counts"] >= 84)
        populations: dict[str, object] = {}
        for name, ids in (("all", np.arange(30)), ("covered", covered)):
            if len(ids) == 0:
                populations[name] = None
                continue
            prediction = ridge_prediction(
                train, development, target_train, centers[ids], background=background
            )
            predictions[f"{policy}_{name}"] = prediction
            populations[name] = exact_rmse(context, target, prediction)
            print(
                f"{arm}/{treatment}/{policy}/{name}: common-target fidelity verified.",
                flush=True,
            )
        report[policy] = populations
    with context.outputs["predictions"].open("wb") as stream:
        np.savez(stream, allow_pickle=False, **predictions)
    context.outputs["fidelity"].write_text(
        json.dumps(
            {
                "arm": arm,
                "treatment": treatment,
                "candidate_sha256": digest,
                "consensus_sha256": fit_digest,
                "coefficients_sha256": coefficient_digest,
                "train_nuisance_sha256": train_nuisance_digest,
                "development_nuisance_sha256": dev_nuisance_digest,
                "decoder_ridge": RIDGE,
                "diagnostics": diagnostics,
                "report": report,
            },
            separators=(",", ":"),
        )
    )
