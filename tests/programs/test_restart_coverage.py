"""Check how candidate labels contribute to restart coverage."""

import numpy as np
import pytest

from bami.diagnostics.restart_coverage import coverage_from_fit, restart_counts


def test_multiple_candidates_give_one_vote() -> None:
    assignments = np.array([[1, 1, 2], [2, 0, 2], [2, 2, 2]])
    assert restart_counts(assignments, 4).tolist() == [1, 1, 3, 0]


@pytest.mark.parametrize("labels", [[[-1]], [[2]], [[0.5]], [[True]], [], [0, 1]])
def test_invalid_labels(labels: list[object]) -> None:
    with pytest.raises(ValueError, match="invalid restart assignments"):
        restart_counts(np.array(labels), 2)


def test_reject_different_fit_before_decoding() -> None:
    with pytest.raises(ValueError, match="published archive"):
        coverage_from_fit(b"another run")
