"""Fit the three control representations on a common training population.

The input has one row per training control and one column per selected gene.
Each output contains 12 by 30 candidate programs with a final feature axis
of 2,000 genes (Poisson Clip) or 4,000 signed channels (NB10 and Linear Double).
"""

from hashlib import sha256
from typing import Literal

import numpy as np
import torch
from viper.stages import StageContext, build

from bami.data.cnmf_representation import (
    RepresentationConfig,
    read_expression,
    transform_expression,
)
from bami.data.control_programs import (
    ControlProgramFitConfig,
    _fit_nmf_restarts,
    _regress_control_expression,
)


class CandidateConfig(ControlProgramFitConfig):
    """Select the transformation applied before the paired NMF restarts."""

    seed: int = 9
    treatment: Literal["nb10_full", "linear_double", "poisson_clip"]


def validate_count_exposure(counts: torch.Tensor, exposure: torch.Tensor) -> None:
    """Require finite nonnegative integer counts and finite positive exposures."""
    if counts.ndim != 2 or exposure.shape != (counts.shape[0],):
        raise ValueError("Counts and full-library exposure axes disagree")
    if exposure.dtype != torch.float64:
        raise ValueError("Full-library exposure must use binary64")
    if (
        not torch.isfinite(counts).all().item()
        or (counts < 0).any().item()
        or (counts != counts.round()).any().item()
        or not torch.isfinite(exposure).all().item()
        or (exposure <= 0).any().item()
    ):
        raise ValueError("Poisson inputs require integer counts and positive exposure")


@torch.no_grad()
def fit_poisson_rates(counts: torch.Tensor, exposure: torch.Tensor) -> torch.Tensor:
    r"""Fit positive gene rates by the training-only Poisson likelihood.

    For C_ig ~ Poisson(L_i * lambda_g), the negative log likelihood has derivative
    with respect to log(lambda_g) equal to lambda_g * sum_i L_i - sum_i C_ig. Its second derivative is positive
    for positive exposure and rate. Thus lambda_g = sum_i C_ig / sum_i L_i
    is the unique positive optimum when the training gene total is positive.
    """
    validate_count_exposure(counts, exposure)
    rates = counts.sum(dim=0, dtype=torch.float64) / exposure.sum()
    if not torch.isfinite(rates).all().item() or (rates <= 0).any().item():
        raise ValueError("A training gene has no finite positive Poisson rate")
    return rates


def signed_feature_axis(genes: np.ndarray) -> np.ndarray:
    """Specify positive channels, then negative channels, on the same gene axis."""
    axis = genes.astype(str)
    if axis.ndim != 1 or len(np.unique(axis)) != len(axis):
        raise ValueError("Invalid original gene axis")
    return np.concatenate(
        (np.char.add("positive:", axis), np.char.add("negative:", axis))
    )


def linear_residuals(
    context: StageContext[CandidateConfig],
    counts: torch.Tensor,
    libraries: torch.Tensor,
    cells: np.ndarray,
    genes: np.ndarray,
) -> tuple[torch.Tensor, dict[str, np.ndarray]]:
    """Subtract only the intercept of the training nuisance regression.

    The regression includes mitochondrial percentage and immediate-early
    expression. Its first coefficient is the intercept for each gene.
    """
    with context.input_file("train_nuisance").open() as stream, np.load(stream) as data:
        if not np.array_equal(cells, data["cell_ids"]) or not np.array_equal(
            genes, data["gene_ids"]
        ):
            raise ValueError("Nuisance measurements and training axes differ")
        nuisance = torch.from_numpy(data["standardized"]).to(counts.device)
    if nuisance.shape != (len(cells), 2) or nuisance.dtype != counts.dtype:
        raise ValueError("Expected two standardized covariates per control")
    linear = RepresentationConfig(library_normalize=True, log1p=False, variance_scale=True)
    scaled, sd = transform_expression(counts, libraries, linear)
    residual, coefficients = _regress_control_expression(scaled, nuisance)
    design = torch.cat((torch.ones_like(nuisance[:, :1]), nuisance), dim=1).double()
    error = (design.T @ residual.double()).abs().max().item()
    scale = (design.abs().T @ scaled.double().abs()).max().item()
    if not torch.isfinite(coefficients).all() or error > 1e-4 * max(1.0, scale):
        raise ValueError("Training regression failed its normal-equation check")
    intercept = coefficients[0]
    return scaled - intercept, {
        "training_sd": sd.cpu().numpy(),
        "intercept": intercept.cpu().numpy(),
    }


@build(config=CandidateConfig)
def fit_candidates(context: StageContext[CandidateConfig]) -> None:
    """Fit one transform on training cells and record unit-length candidates."""
    cfg = context.config
    if (cfg.n_restarts, cfg.n_programs, cfg.max_iterations) != (12, 30, 500):
        raise ValueError("The paired fits require 12 restarts, 30 programs and 500 updates")
    if cfg.program_regularization or cfg.cell_weight_regularization:
        raise ValueError("The paired fits require zero regularization")
    counts, libraries, cells, genes = read_expression(context, "train")
    if counts.shape != (len(cells), 2000) or len(genes) != 2000:
        raise ValueError("Unexpected control panel dimensions")

    # 1. Library sizes cover all atlas genes, including genes outside the panel.
    if cfg.treatment == "linear_double":
        residual, parameters = linear_residuals(context, counts, libraries, cells, genes)
    else:
        rates = fit_poisson_rates(counts, libraries)
        mean = libraries[:, None] * rates
        if cfg.treatment == "nb10_full":
            variance = mean + mean.square() / 10
            parameters = {"rates": rates.cpu().numpy()}
        else:
            variance = mean
            parameters = {"poisson_rates": rates.cpu().numpy()}
        residual = ((counts - mean) / variance.sqrt()).float()

    # 2. Signed channels keep the positive and negative parts in gene order.
    values = residual.clamp_min(0)
    if cfg.treatment != "poisson_clip":
        weight = 2 if cfg.treatment == "linear_double" else 1
        values = torch.cat((values, weight * (-residual).clamp_min(0)), dim=1)
        parameters["feature_ids"] = signed_feature_axis(genes)
    if not torch.isfinite(values).all():
        raise ValueError("Nonfinite NMF input")

    # 3. Reset the generator immediately before each paired set of restarts.
    torch.manual_seed(cfg.seed)
    rng = sha256(torch.cuda.get_rng_state(values.device).cpu().numpy().tobytes())
    programs, _, rmse, iterations = _fit_nmf_restarts(values, cfg)
    raw = programs.cpu().numpy()
    norms = np.linalg.norm(raw, axis=2, keepdims=True)
    if np.any(norms <= 0) or not np.isfinite(norms).all():
        raise ValueError("Invalid candidate norms")

    # 4. Keep the original scales alongside the unit vectors used for clustering.
    with context.outputs["candidates"].open("wb") as stream:
        np.savez(
            stream,
            treatment=cfg.treatment,
            programs=np.ascontiguousarray(raw / norms, dtype=np.float32),
            unnormalized_programs=raw,
            program_norms=norms,
            gene_ids=genes,
            cell_ids=cells,
            seed=cfg.seed,
            initial_rng_sha256=rng.hexdigest(),
            restart_rmse=rmse.cpu().numpy(),
            iterations=iterations,
            **parameters,
        )
