"""Exercise the gene axis and weight snapshot used by program comparisons."""

import numpy as np
import pytest
from numpy.typing import NDArray

from bami.programs import GeneProgram


def test_preserve_center() -> None:
    """Keep stored order and scale after the caller mutates the source matrix."""
    source = np.array([[3, 4]], dtype=np.float32)
    program = GeneProgram(("B", "A"), source[0])
    source.fill(0)
    assert program.gene_ids == ("B", "A")
    np.testing.assert_array_equal(program.weights, [3, 4])
    assert program.weights.dtype == np.float32
    with pytest.raises(ValueError, match="read-only"):
        program.weights[0] = 0
    zero = GeneProgram(("B", "A"), source[0])
    assert np.count_nonzero(zero.weights) == 0


@pytest.mark.parametrize(
    ("ids", "weights", "reason"),
    [
        ((), np.array([], dtype=np.float32), "gene identifiers"),
        (("A", ""), np.zeros(2, dtype=np.float32), "gene identifiers"),
        (("A", "A"), np.zeros(2, dtype=np.float32), "gene identifiers"),
        (("A",), np.zeros(2, dtype=np.float32), "one float32 weight"),
        (("A",), np.zeros((1, 1), dtype=np.float32), "one float32 weight"),
        (("A",), np.zeros(1, dtype=np.float64), "one float32 weight"),
        (("A",), np.array([np.nan], dtype=np.float32), "finite program"),
        (("A",), np.array([np.inf], dtype=np.float32), "finite program"),
    ],
)
def test_reject_invalid_center(
    ids: tuple[str, ...], weights: NDArray[np.float32], reason: str
) -> None:
    """Reject ambiguous axes, malformed arrays and nonfinite measurements."""
    with pytest.raises(ValueError, match=reason):
        GeneProgram(ids, weights)
