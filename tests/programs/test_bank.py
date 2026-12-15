"""Verify faithful decoding and admission of fitted gene program banks."""

from io import BytesIO
from typing import Any
from unittest.mock import Mock

import numpy as np
import pytest
from numpy.typing import NDArray
from viper.artifact_values import FileObject

from bami.programs import GeneProgramBank, load_gene_program_bank


def _fit(**arrays: NDArray[Any]) -> FileObject:
    """Serialize named arrays using the same format as the fit producer."""

    stream = BytesIO()
    np.savez(stream, allow_pickle=False, **arrays)
    stream.seek(0)

    source = Mock(spec=FileObject)
    source.open.return_value = stream
    return source


def test_decode_sparse_bank() -> None:
    """Preserve sparse keys, gene order and every original weight bit."""

    # Both axes deliberately differ from their sorted order.
    gene_ids = np.array(["B", "A", "C"])
    cluster_ids = np.array([15, 13], dtype=np.int32)

    programs = np.array(
        [
            [3.0, 4.0, -0.0],
            [0.0, 5.0, 12.0],
        ],
        dtype=np.float32,
    )

    bank = load_gene_program_bank(
        _fit(
            gene_ids=gene_ids,
            retained_cluster_ids=cluster_ids,
            programs=programs,
        )
    )

    assert bank.gene_ids == ("B", "A", "C")

    assert bank.retained_cluster_ids.dtype == np.dtype("<i4")
    assert bank.retained_cluster_ids.shape == (2,)
    np.testing.assert_array_equal(bank.retained_cluster_ids, cluster_ids)

    assert bank.programs.dtype == np.dtype("<f4")
    assert bank.programs.shape == (2, 3)
    assert bank.programs.tobytes() == programs.tobytes()

    assert not bank.programs.flags.writeable
    assert not bank.retained_cluster_ids.flags.writeable


@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        # Missing source fields.
        ("gene_ids", None),
        ("retained_cluster_ids", None),
        ("programs", None),
        # Invalid shared gene axis.
        ("gene_ids", np.array(["A", "A"])),
        ("gene_ids", np.array(["A", ""])),
        ("gene_ids", np.array([1, 2])),
        ("gene_ids", np.array([["A", "B"]])),
        # Invalid key column.
        ("retained_cluster_ids", np.array([13, 13], dtype=np.int32)),
        ("retained_cluster_ids", np.array([-1, 15], dtype=np.int32)),
        ("retained_cluster_ids", np.array([13, 15], dtype=np.int64)),
        ("retained_cluster_ids", np.array([13], dtype=np.int32)),
        ("retained_cluster_ids", np.array([[13, 15]], dtype=np.int32)),
        # Invalid matrix representation or alignment.
        ("programs", np.ones((2, 2), dtype=np.float64)),
        ("programs", np.ones((3, 2), dtype=np.float32)),
        ("programs", np.ones((2, 3), dtype=np.float32)),
        ("programs", np.ones(4, dtype=np.float32)),
        # Corruption in the second row invalidates the entire bank.
        ("programs", np.array([[1, 2], [3, np.nan]], dtype=np.float32)),
        ("programs", np.array([[1, 2], [3, np.inf]], dtype=np.float32)),
        ("programs", np.array([[1, 2], [3, -np.inf]], dtype=np.float32)),
    ],
)
def test_reject_misaligned_bank(
    field: str,
    replacement: NDArray[Any] | None,
) -> None:
    """Reject malformed source columns before constructing a lookup."""

    arrays: dict[str, NDArray[Any]] = {
        "gene_ids": np.array(["B", "A"]),
        "retained_cluster_ids": np.array([15, 13], dtype=np.int32),
        "programs": np.ones((2, 2), dtype=np.float32),
    }

    if replacement is None:
        del arrays[field]
    else:
        arrays[field] = replacement

    with pytest.raises(ValueError, match="control program schema"):
        load_gene_program_bank(_fit(**arrays))


@pytest.mark.parametrize(
    ("n_programs", "n_genes"),
    [(0, 2), (2, 0), (0, 0)],
)
def test_reject_empty_bank(n_programs: int, n_genes: int) -> None:
    """Require at least one retained program and one gene."""

    source = _fit(
        gene_ids=np.array(["B", "A"])[:n_genes],
        retained_cluster_ids=np.arange(n_programs, dtype=np.int32),
        programs=np.zeros((n_programs, n_genes), dtype=np.float32),
    )

    with pytest.raises(ValueError, match="control program schema"):
        load_gene_program_bank(source)


def test_bank_snapshot_isolation() -> None:
    """Preserve both source columns independently of caller mutations."""

    cluster_ids = np.array([15, 13], dtype=np.int32)
    programs = np.array([[3, 4], [5, 12]], dtype=np.float32)

    bank = GeneProgramBank(
        gene_ids=("B", "A"),
        retained_cluster_ids=cluster_ids,
        programs=programs,
    )

    # Mutate both original arrays after construction.
    cluster_ids.fill(0)
    programs.fill(0)

    np.testing.assert_array_equal(bank.retained_cluster_ids, [15, 13])
    np.testing.assert_array_equal(bank.programs, [[3, 4], [5, 12]])

    # Immutable backing storage prevents write access restoration.
    with pytest.raises(ValueError):
        bank.retained_cluster_ids.setflags(write=True)

    with pytest.raises(ValueError):
        bank.programs.setflags(write=True)

    # Each access produces an independent array header.
    assert bank.programs is not bank.programs
    assert bank.retained_cluster_ids is not bank.retained_cluster_ids
