"""Check split coverage, score bounds and the assignment certificate."""

from fractions import Fraction
from itertools import combinations, permutations

import numpy as np
import pytest
from scipy.optimize import linear_sum_assignment

from bami.diagnostics.consensus_matching import classify, diagnostics, verify_assignment
from bami.diagnostics.consensus_recovery import restart_partitions
from bami.diagnostics.restart_similarity import Interval
from scripts.recovery_paper import compare_replay


def test_every_half_appears_once():
    """Cover every six-restart subset once, with its complement."""
    splits = list(restart_partitions())
    assert len(splits) == 462
    assert {group for pair in splits for group in pair} == set(
        combinations(range(12), 6)
    )
    for left, right in splits:
        assert 0 in left and set(left).isdisjoint(right)


def bounds(values):
    """Encode a small integer matrix as degenerate dyadic enclosures."""
    return [
        [Interval(Fraction(int(x), 16), Fraction(int(x), 16)) for x in row]
        for row in values
    ]


@pytest.mark.parametrize("shape", [(2, 3), (3, 2), (3, 3)])
def test_dual_against_exhaustive_search(shape):
    """Accept exactly the maximum-weight assignments in both orientations."""
    rng = np.random.default_rng(32)
    for _ in range(10):
        matrix = rng.integers(0, 16, size=shape)
        small, large = sorted(shape)
        indices = range(small)
        candidates = [
            list(zip(indices, p, strict=True))
            if shape[0] <= shape[1]
            else list(zip(p, indices, strict=True))
            for p in permutations(range(large), small)
        ]
        totals = [sum(matrix[i, j] for i, j in pairs) for pairs in candidates]
        for pairs, total in zip(candidates, totals, strict=True):
            if total == max(totals):
                verify_assignment(bounds(matrix), pairs)
            else:
                with pytest.raises(ValueError, match="optimality"):
                    verify_assignment(bounds(matrix), pairs)


def test_unmatched_penalty_and_assignment():
    """Penalize the third center and reject duplicate columns."""
    matrix = np.array([[16, 0, 1], [0, 16, 2]])
    i, j = linear_sum_assignment(matrix, maximize=True)
    row = diagnostics(bounds(matrix), list(zip(i.tolist(), j.tolist(), strict=True)))
    assert row["matched_cosine"] == 1 and row["mutual"] == 2
    assert row["recovery"] == 2 / 3 and row["unmatched"] == 1
    with pytest.raises(ValueError, match="one-to-one"):
        verify_assignment(bounds(matrix), [(0, 0), (1, 0)])


def test_unresolved_optimum():
    """Reject an apparent tie when a competing assignment could score higher."""
    row = Interval(Fraction(0), Fraction(1))
    with pytest.raises(ValueError, match="optimality"):
        verify_assignment([[row, row]], [(0, 0)])


def test_reference_classification():
    """Separate collapsed, exchanged, retained and other assignments."""
    matches = {(0, 1), (1, 0)}
    assert classify([0, 1], [1, 0], matches) == "aligned"
    assert classify([0, 1], [0, 1], matches) == "swapped"
    assert classify([0, 1], [1, 1], matches) == "same_neighbor"
    assert classify([0, 1], [1, 2], matches) == "other"


def test_tamper():
    """Detect changed evidence even when Python considers the values equal."""
    with pytest.raises(ValueError, match="partition 1"):
        compare_replay([{"matches": [1]}], [{"matches": [True]}])
