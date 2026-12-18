"""Verify gene program admission, representation and snapshot isolation."""

import struct
from typing import cast

import numpy as np
import pytest
from numpy.typing import NDArray

from bami.programs import GeneProgram


def test_reuse_only_the_validated_gene_axis() -> None:
    """An equal tuple containing a str subclass still requires full admission."""

    class Label(str):
        pass

    genes = ("A", "B")
    weights = np.ones(2, dtype=np.float32)
    GeneProgram(genes, weights)
    assert GeneProgram(genes, weights).gene_ids is genes
    lookalike = (Label("A"), "B")
    assert lookalike == genes
    with pytest.raises(ValueError, match="gene identifiers"):
        GeneProgram(lookalike, weights)
    with pytest.raises(ValueError, match="finite"):
        GeneProgram(genes, np.array([0.0, np.nan], dtype=np.float32))


def test_preserve_center() -> None:
    """Preserve gene order, original scale and the exact fitted weights."""

    # Deliberately use a nonalphabetical gene axis and a nonunit vector.
    # Either sorting or normalization would change this program.
    source = np.array([[3.0, 4.0]], dtype=np.float32)

    program = GeneProgram(
        gene_ids=("B", "A"),
        weights=source[0],
    )

    # Construct the expected representation independently of NumPy's
    # serialization and the GeneProgram constructor.
    expected = struct.pack("<2f", 3.0, 4.0)

    # The original matrix remains under the caller's control.
    # Changing it must leave the constructed program unchanged.
    source.fill(0)

    observed = program.weights

    assert program.gene_ids == ("B", "A")
    assert observed.shape == (2,)
    assert observed.dtype == np.dtype("<f4")
    assert observed.tobytes() == expected
    assert not observed.flags.writeable

    # Ordinary assignment must fail.
    with pytest.raises(ValueError, match="read-only"):
        observed[0] = 99.0

    # The underlying storage must also prevent a caller from restoring
    # write permission and subsequently modifying the weights.
    with pytest.raises(ValueError):
        observed.setflags(write=True)


def test_isolate_array_metadata() -> None:
    """Keep caller-controlled array metadata separate from future reads."""

    program = GeneProgram(
        gene_ids=("B", "A"),
        weights=np.array([3.0, 4.0], dtype=np.float32),
    )

    first = program.weights
    second = program.weights

    # Both arrays interpret the same immutable weight storage.
    # Each caller receives its own array header.
    assert first is not second
    assert np.shares_memory(first, second)

    # ALIGNED is array metadata. Changing it leaves the payload intact.
    assert first.flags.aligned
    first.setflags(align=False)

    assert not first.flags.aligned
    assert second.flags.aligned
    assert program.weights.flags.aligned

    assert program.weights.tobytes() == struct.pack("<2f", 3.0, 4.0)


def test_preserve_binary32_representation() -> None:
    """Preserve signed zero and finite binary32 boundary values exactly."""

    # Specify the expected IEEE binary32 words directly.
    #
    # 0x00000000  positive zero
    # 0x80000000  negative zero
    # 0x00000001  smallest positive subnormal
    # 0x7F7FFFFF  largest positive finite value
    expected = struct.pack(
        "<4I",
        0x00000000,
        0x80000000,
        0x00000001,
        0x7F7FFFFF,
    )

    source = np.frombuffer(expected, dtype="<f4").copy()

    program = GeneProgram(
        gene_ids=("A", "B", "C", "D"),
        weights=source,
    )

    assert program.weights.tobytes() == expected


def test_accept_zero_center() -> None:
    """Allow a zero vector to reach the metric's undefinedness policy."""

    program = GeneProgram(
        gene_ids=("A", "B"),
        weights=np.zeros(2, dtype=np.float32),
    )

    assert np.count_nonzero(program.weights) == 0
    assert program.weights.tobytes() == struct.pack("<2f", 0.0, 0.0)


@pytest.mark.parametrize(
    ("ids", "weights", "reason"),
    [
        # Gene axis admission.
        ((), np.zeros(0, dtype=np.float32), "gene identifiers"),
        (("A", ""), np.zeros(2, dtype=np.float32), "gene identifiers"),
        (("A", "A"), np.zeros(2, dtype=np.float32), "gene identifiers"),
        # Runtime types that Python annotations alone cannot enforce.
        ("AB", np.zeros(2, dtype=np.float32), "gene identifiers"),
        (["A", "B"], np.zeros(2, dtype=np.float32), "gene identifiers"),
        ((7,), np.zeros(1, dtype=np.float32), "gene identifiers"),
        (([],), np.zeros(1, dtype=np.float32), "gene identifiers"),
        # Surrogate code points cannot faithfully cross our UTF-8 boundary.
        (("\ud800",), np.zeros(1, dtype=np.float32), "gene identifiers"),
        (
            ("\ud834\udd1e",),
            np.zeros(1, dtype=np.float32),
            "gene identifiers",
        ),
        # Weight alignment, dimensionality and representation.
        (("A",), np.zeros(2, dtype=np.float32), "one float32 weight"),
        (("A",), np.zeros((1, 1), dtype=np.float32), "one float32 weight"),
        (("A",), np.zeros(1, dtype=np.float64), "one float32 weight"),
        (("A",), np.zeros(1, dtype=np.int32), "one float32 weight"),
        (("A",), [1.0], "one float32 weight"),
        # Exclude all classes of nonfinite numerical values.
        (("A",), np.array([np.nan], dtype=np.float32), "finite program"),
        (("A",), np.array([np.inf], dtype=np.float32), "finite program"),
        (("A",), np.array([-np.inf], dtype=np.float32), "finite program"),
    ],
)
def test_reject_invalid_center(
    ids: object,
    weights: object,
    reason: str,
) -> None:
    """Reject invalid representations at the constructor boundary."""

    # Intentionally violate the static interface to exercise runtime
    # admission. cast leaves the supplied Python objects unchanged.
    with pytest.raises(ValueError, match=reason):
        GeneProgram(
            gene_ids=cast(tuple[str, ...], ids),
            weights=cast(NDArray[np.float32], weights),
        )
