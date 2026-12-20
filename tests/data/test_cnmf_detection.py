"""Focused invariants for detection and selective signed representations."""

import torch

from bami.data.cnmf_detection import (
    ARMS,
    fit_detection_rates,
    representation,
    training_parameters,
)


def test_mechanisms_are_nonnegative_and_preserve_axes() -> None:
    counts = torch.tensor([[0.0, 3.0], [2.0, 1.0], [1.0, 0.0], [0.0, 4.0]])
    exposure = torch.tensor([10.0, 10.0, 10.0, 10.0], dtype=torch.float64)
    parameters = training_parameters(
        counts,
        exposure,
        torch.ones(2, dtype=torch.float64),
        torch.tensor([500.0, 1500.0]),
    )
    parameters["detection_rates"] = fit_detection_rates(counts, exposure)
    for arm in ARMS:
        matrix = representation(counts, exposure, parameters, arm)
        width = 2 if arm in ("detection", "detection_scaled_guarded") else 4
        assert matrix.shape == (4, width)
        assert torch.isfinite(matrix).all()
        assert (matrix >= 0).all()


def test_negative_strata_partition_signed_magnitude() -> None:
    counts = torch.tensor([[0.0, 3.0], [2.0, 1.0], [1.0, 0.0], [0.0, 4.0]])
    exposure = torch.tensor([10.0, 10.0, 10.0, 10.0], dtype=torch.float64)
    parameters = training_parameters(
        counts,
        exposure,
        torch.ones(2, dtype=torch.float64),
        torch.tensor([500.0, 1500.0]),
    )
    zero = representation(counts, exposure, parameters, "linear_zero")
    detected = representation(counts, exposure, parameters, "linear_detected")
    double = representation(counts, exposure, parameters, "linear_double")
    assert torch.equal(zero[:, :2], detected[:, :2])
    assert torch.equal(zero[:, :2], double[:, :2])
    assert torch.equal(2 * (zero[:, 2:] + detected[:, 2:]), double[:, 2:])
    assert (zero[:, 2:][counts > 0] == 0).all()
    assert (detected[:, 2:][counts == 0] == 0).all()
    nb_zero = representation(counts, exposure, parameters, "nb10_zero")
    nb_detected = representation(counts, exposure, parameters, "nb10_detected")
    nb_full = representation(counts, exposure, parameters, "nb10_full")
    assert torch.equal(nb_zero[:, 2:] + nb_detected[:, 2:], nb_full[:, 2:])


def test_detection_residuals_use_frozen_depth_and_frequency() -> None:
    counts = torch.tensor([[0.0, 1.0], [1.0, 0.0], [1.0, 1.0]])
    exposure = torch.tensor([10.0, 20.0, 30.0], dtype=torch.float64)
    params = training_parameters(
        counts, exposure, torch.ones(2, dtype=torch.float64), torch.zeros(2)
    )
    actual = representation(counts, exposure, params, "detection_poisson")
    mean = exposure[:, None] * params["rates"]
    p = 1 - torch.exp(-mean)
    expected = (((counts > 0).to(torch.float64) - p) / (p * (1 - p)).sqrt()).float()
    assert torch.allclose(actual[:, :2] - actual[:, 2:], expected)
    centered = representation(counts, exposure, params, "detection_centered")
    assert torch.allclose(
        (centered[:, :2] - centered[:, 2:]).mean(dim=0), torch.zeros(2), atol=1e-7
    )


def test_constant_detection_gene_uses_unit_scale() -> None:
    counts = torch.tensor([[1.0, 0.0], [2.0, 1.0], [3.0, 1.0]])
    exposure = torch.tensor([10.0, 10.0, 10.0], dtype=torch.float64)
    params = training_parameters(
        counts, exposure, torch.ones(2, dtype=torch.float64), torch.zeros(2)
    )
    actual = representation(counts, exposure, params, "detection_scaled_guarded")
    assert torch.equal(actual[:, 0], torch.ones(3))
    assert actual.max() < 3


def test_smoothed_detection_likelihood_matches_equal_exposure_solution() -> None:
    counts = torch.tensor([[1.0, 0.0, 1.0], [1.0, 0.0, 0.0], [1.0, 0.0, 1.0]])
    exposure = torch.full((3,), 10.0, dtype=torch.float64)
    rates = fit_detection_rates(counts, exposure)
    probability = -torch.expm1(-10 * rates)
    expected = ((counts > 0).sum(dim=0).double() + 0.5) / 4
    assert torch.allclose(probability, expected, atol=1e-9, rtol=1e-9)
