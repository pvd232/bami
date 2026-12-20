"""Focused exact arithmetic and null-control checks."""

import numpy as np
import pytest
import torch
from scipy.stats import mannwhitneyu

from bami.diagnostics.cnmf_biological_validation import (
    doubled_ranks,
    effects,
    matching,
    null_membership,
    null_rank_sums,
    permutation_indices,
)


def test_tie_aware_effect_agrees_with_scipy() -> None:
    weights = np.asarray([[0.0, 1.0, 1.0, 3.0, 4.0]])
    membership = np.asarray([[True], [False], [True], [True], [False]], dtype=np.bool_)
    ranks = doubled_ranks(weights)
    value = effects(ranks @ membership.astype(np.int64), membership)[0, 0]
    u = mannwhitneyu(
        weights[0, membership[:, 0]], weights[0, ~membership[:, 0]]
    ).statistic
    assert value == pytest.approx(2 * u / 6 - 1)


def test_matched_permutations_preserve_strata_and_geometry() -> None:
    strata = np.asarray([0, 0, 1, 1, 1, 2, 2, 2], dtype=np.int64)
    weights = np.arange(24, dtype=np.float64).reshape(3, 8)
    for row in permutation_indices(8, 10, 9, strata):
        np.testing.assert_array_equal(strata[row], strata)
        np.testing.assert_array_equal(
            weights[:, row] @ weights[:, row].T, weights @ weights.T
        )


def test_matching_accounts_for_unmatched_and_negative_phases() -> None:
    pairs, score = matching(np.asarray([[0.7, -0.9, 0.1], [0.6, 0.5, -0.3]]))
    assert set(pairs) == {(0, 0), (1, 1)}
    assert score == pytest.approx(1.2 / 3)


@pytest.mark.skipif(not torch.cuda.is_available(), reason="Requires CUDA")
def test_gpu_rank_sums_match_integer_cpu() -> None:
    rng = np.random.default_rng(9)
    weights = rng.integers(0, 7, size=(6, 41)).astype(np.float64)
    membership = rng.integers(0, 2, size=(41, 8)).astype(np.bool_)
    indices = permutation_indices(41, 21, 9, None)
    ranks = doubled_ranks(weights)
    actual = null_rank_sums(
        ranks, membership, indices, null_membership(membership, indices)
    )
    expected = np.stack(
        [ranks @ membership[row].astype(np.int64) for row in indices], axis=1
    )
    np.testing.assert_array_equal(actual, expected)
