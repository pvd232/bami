"""Training-only nonnegative background representations for CNMF-03b."""

import torch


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
