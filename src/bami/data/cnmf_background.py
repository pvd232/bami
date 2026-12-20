"""Training-only nonnegative background representations for CNMF-03b."""

from dataclasses import dataclass

import numpy as np
import torch

from bami.data.control_programs import ControlProgramFitConfig, _initialize_nmf_factors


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

    For C_ig ~ Poisson(L_i * lambda_g), the derivative in log(lambda_g)
    is lambda_g * sum_i L_i - sum_i C_ig. Its second derivative is positive
    for positive exposure and rate. Thus lambda_g = sum_i C_ig / sum_i L_i
    is the unique positive optimum when the training gene total is positive.
    """
    validate_count_exposure(counts, exposure)
    rates = counts.sum(dim=0, dtype=torch.float64) / exposure.sum()
    if not torch.isfinite(rates).all().item() or (rates <= 0).any().item():
        raise ValueError("A training gene has no finite positive Poisson rate")
    return rates


@torch.no_grad()
def poisson_pearson_residuals(
    counts: torch.Tensor, exposure: torch.Tensor, rates: torch.Tensor
) -> torch.Tensor:
    r"""Use a frozen rate to calculate (C_ig - L_i lambda_g) / sqrt(L_i lambda_g).

    Evaluate means and residuals in binary64 before casting once to the
    solver's binary32 expression representation. Do not scale again.
    """
    validate_count_exposure(counts, exposure)
    if (
        rates.shape != (counts.shape[1],)
        or rates.dtype != torch.float64
        or not torch.isfinite(rates).all().item()
        or (rates <= 0).any().item()
    ):
        raise ValueError("Invalid frozen Poisson rate vector")
    mean = exposure[:, None] * rates[None, :]
    if not torch.isfinite(mean).all().item() or (mean <= 0).any().item():
        raise ValueError("Poisson means must be finite and positive")
    residuals = ((counts.to(torch.float64) - mean) / mean.sqrt()).to(torch.float32)
    if not torch.isfinite(residuals).all().item():
        raise ValueError("Nonfinite Poisson residual")
    return residuals


def split_signed_residuals(residual: torch.Tensor) -> torch.Tensor:
    r"""Encode R exactly as [max(R,0) | max(-R,0)] in the original gene order."""
    if residual.ndim != 2 or not torch.isfinite(residual).all().item():
        raise ValueError("Expected finite cell-by-gene residuals")
    positive = residual.clamp_min(0)
    negative = (-residual).clamp_min(0)
    if not torch.equal(positive - negative, residual):
        raise ArithmeticError("Signed channel projection lost information")
    return torch.cat((positive, negative), dim=1)


def signed_feature_axis(genes: np.ndarray) -> np.ndarray:
    """Specify positive channels, then negative channels, on the same gene axis."""
    axis = genes.astype(str)
    if axis.ndim != 1 or len(np.unique(axis)) != len(axis):
        raise ValueError("Invalid original gene axis")
    return np.concatenate(
        (np.char.add("positive:", axis), np.char.add("negative:", axis))
    )


@dataclass(frozen=True)
class BackgroundFit:
    """Batched NMF factors plus the independent per-restart background evidence."""

    programs: torch.Tensor
    usage: torch.Tensor
    backgrounds: torch.Tensor
    rmse: torch.Tensor
    iterations: int
    history: torch.Tensor
    history_iterations: tuple[int, ...]


def optimal_background(
    values_mean: torch.Tensor, usage: torch.Tensor, programs: torch.Tensor
) -> torch.Tensor:
    r"""Solve the nonnegative intercept block of ||Z - 1 b^T - W H||² exactly.

    The derivative for gene g is n*b_g - sum_i(Z_ig - (WH)_ig).
    With b_g >= 0, the optimum is the positive part of the mean residual.
    Accumulate means and form their product in binary64; cast once to fit dtype.
    """
    usage_mean = usage.mean(dim=1, dtype=torch.float64)
    fitted_mean = (usage_mean[:, None, :] @ programs.to(torch.float64)).squeeze(1)
    return (values_mean[None, :] - fitted_mean).clamp_min(0).to(programs.dtype)


def background_program_update(
    h: torch.Tensor, w: torch.Tensor, z: torch.Tensor, b: torch.Tensor, epsilon: float
) -> torch.Tensor:
    """Multiplicative H update with W^T 1 b^T in the denominator."""
    wt = w.transpose(1, 2)
    numerator = wt @ z.unsqueeze(0)
    denominator = (wt @ w) @ h + w.sum(dim=1)[:, :, None] * b[:, None, :]
    return h * (numerator / (denominator + epsilon))


def background_usage_update(
    w: torch.Tensor,
    numerator: torch.Tensor,
    gram: torch.Tensor,
    background_product: torch.Tensor,
    epsilon: float,
) -> torch.Tensor:
    """Multiplicative W update with the fixed background's b^T H^T product."""
    denominator = w @ gram + background_product
    return w * (numerator / (denominator + epsilon))


@torch.no_grad()
def measure_background_rmse(
    values: torch.Tensor,
    usage: torch.Tensor,
    programs: torch.Tensor,
    backgrounds: torch.Tensor,
) -> torch.Tensor:
    """Measure direct residual RMSE for each restart without materializing all at once."""
    errors = torch.empty(programs.shape[0], dtype=torch.float64, device=values.device)
    for r in range(programs.shape[0]):
        residual = torch.addmm(values - backgrounds[r], usage[r], programs[r], alpha=-1)
        errors[r] = (
            torch.linalg.vector_norm(residual, dtype=torch.float64)
            / values.numel() ** 0.5
        )
    if not torch.isfinite(errors).all().item():
        raise FloatingPointError("Nonfinite background-model residual")
    return errors


@torch.no_grad()
def fit_learned_background(
    values: torch.Tensor, config: ControlProgramFitConfig
) -> BackgroundFit:
    """Alternate H, W, and the exact nonnegative shared-background block.

    Keep the original W/H initialization, ordering, epsilon, bounds, stopping
    threshold and update budget. Begin with b=0; record directly measured
    objectives at the configured check interval. No residual clipping is used.
    """
    if config.program_regularization != 0 or config.cell_weight_regularization != 0:
        raise ValueError("The background comparison requires zero regularization")
    h, w = _initialize_nmf_factors(values, config)
    b = values.new_zeros((config.n_restarts, values.shape[1]))
    mean = values.mean(dim=0, dtype=torch.float64)
    update_h = background_program_update
    update_w = background_usage_update
    if config.compile_updates:
        update_h = torch.compile(update_h)
        update_w = torch.compile(update_w)
    history = [measure_background_rmse(values, w, h, b)]
    checkpoints = [0]
    finite = torch.ones((), dtype=torch.bool, device=values.device)
    for iteration in range(1, config.max_iterations + 1):
        h = update_h(h, w, values, b, config.epsilon)
        ht = h.transpose(1, 2)
        w = update_w(
            w, values.unsqueeze(0) @ ht, h @ ht, b[:, None, :] @ ht, config.epsilon
        )
        finite &= torch.isfinite(h).all() & torch.isfinite(w).all()
        h.clamp_(min=config.epsilon, max=config.max_factor_value)
        w.clamp_(min=config.epsilon, max=config.max_factor_value)
        b = optimal_background(mean, w, h)
        finite &= torch.isfinite(b).all()
        if iteration % config.check_every == 0 or iteration == config.max_iterations:
            if not finite.item():
                raise FloatingPointError("Nonfinite background-model update")
            rmse = measure_background_rmse(values, w, h, b)
            history.append(rmse)
            checkpoints.append(iteration)
            if rmse.mean().item() < config.target_mean_rmse:
                break
    return BackgroundFit(
        h, w, b, history[-1], checkpoints[-1], torch.stack(history), tuple(checkpoints)
    )


@torch.no_grad()
def refit_background_usage(
    values: torch.Tensor,
    programs: torch.Tensor,
    background: torch.Tensor,
    config: ControlProgramFitConfig,
) -> torch.Tensor:
    """Infer usage with fixed shared background and fixed consensus programs."""
    if (
        programs.ndim != 2
        or background.shape != (values.shape[1],)
        or programs.shape[1] != values.shape[1]
        or (background < 0).any().item()
        or not torch.isfinite(background).all().item()
    ):
        raise ValueError("Invalid fixed program/background axes")
    ht = programs.T.contiguous()
    numerator = values @ ht
    gram = programs @ ht
    background_product = background[None, :] @ ht
    w = torch.full_like(numerator, config.refit_initial_weight)
    update_w = background_usage_update
    if config.compile_updates:
        update_w = torch.compile(update_w)
    finite = torch.ones((), dtype=torch.bool, device=values.device)
    for iteration in range(1, config.max_iterations + 1):
        w = update_w(w, numerator, gram, background_product, config.epsilon)
        finite &= torch.isfinite(w).all()
        w.clamp_(min=config.epsilon, max=config.max_factor_value)
        if (
            iteration % config.check_every == 0 or iteration == config.max_iterations
        ) and not finite.item():
            raise FloatingPointError("Nonfinite fixed-background usage")
    return w
