"""Observe the paired intercept-only transform and its support inventory."""

import pytest
import torch

from bami.data.cnmf_nuisance import (
    INTERCEPT_THRESHOLDS,
    THRESHOLD_ARMS,
    Treatment,
    treatment_input,
)
from bami.diagnostics.cnmf_nuisance_scores import coordinate_support


@pytest.mark.parametrize("treatment", THRESHOLD_ARMS + ("intercept_clip",))
def test_threshold_uses_only_frozen_intercept(treatment: Treatment) -> None:
    """Every treatment uses the same gene intercept on identical coordinates."""
    z = torch.tensor([[0.0, 4.0], [3.0, 1.0]])
    q = torch.tensor([[9.0, 8.0], [-9.0, -8.0]])
    coefficients = torch.tensor([[2.0, 1.0], [100.0, 100.0], [100.0, 100.0]])
    offsets = torch.ones((2, 2)) * 500
    tau = INTERCEPT_THRESHOLDS[treatment]
    expected = z - tau * coefficients[0]
    signed, clipped = treatment_input(z, q, coefficients, offsets, treatment)
    assert torch.equal(signed, expected)
    assert torch.equal(clipped, expected.clamp_min(0))
    assert clipped.shape == z.shape


def test_support_preserves_order_and_empty_coordinates() -> None:
    """Count clipped positive entries without dropping empty genes or cells."""
    original = torch.tensor([[1.0, 2.0, 0.0], [0.0, 3.0, 4.0]])
    transformed = torch.tensor([[0.0, 0.0, 0.0], [0.0, 2.0, 4.0]])
    assert coordinate_support(original, transformed) == {
        "original_positive_count": 4,
        "positive_to_zero_count": 2,
        "positive_to_zero_fraction": 0.5,
        "nonzero_per_cell": [0, 2],
        "nonzero_per_gene": [0, 1, 1],
        "empty_cell_indices": [0],
        "empty_gene_indices": [0],
    }
