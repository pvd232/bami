"""Check exact partition coverage, identity translation, and source integrity."""

from pathlib import Path

import pytest

from bami.data.gene_catalog import GeneIdentity
from bami.data.gene_partitions import (
    GenePartitions,
    read_rico_partitions,
    resolve_gene_partitions,
)

ROOT = Path(__file__).resolve().parents[2]


def catalog() -> list[GeneIdentity]:
    """Three intervention identities whose canonical order differs from symbol order."""
    return [
        {"perturbation_symbol": "A", "hgnc_id": "HGNC:7"},
        {"perturbation_symbol": "B", "hgnc_id": "HGNC:1"},
        {"perturbation_symbol": "C", "hgnc_id": "HGNC:4"},
        {"perturbation_symbol": "D", "hgnc_id": "HGNC:3"},
    ]


def test_partition_order() -> None:
    """Mapping preserves the original split order rather than sorting HGNC IDs."""
    source: GenePartitions = {"fit": ["C", "A"], "tune": ["D"], "hold": ["B"]}
    assert resolve_gene_partitions(source, catalog()) == {
        "fit": ["HGNC:4", "HGNC:7"],
        "tune": ["HGNC:3"],
        "hold": ["HGNC:1"],
    }


@pytest.mark.parametrize(
    "source",
    [
        {"fit": ["C", "A", "B"], "tune": ["D"], "hold": ["B"]},
        {"fit": ["C", "C", "A"], "tune": ["D"], "hold": ["B"]},
        {"fit": ["A"], "tune": ["D"], "hold": ["B"]},
        {"fit": ["C", "A"], "tune": ["X"], "hold": ["B"]},
        {"fit": [], "tune": ["D"], "hold": ["B", "A", "C"]},
    ],
)
def test_reject_invalid_partition(source: GenePartitions) -> None:
    """Every gene must occur once in exactly one nonempty experimental split."""
    with pytest.raises(ValueError):
        resolve_gene_partitions(source, catalog())


def test_reject_duplicate_catalog_id() -> None:
    """The Lean injectivity assumption is enforced at the resolver boundary."""
    genes = catalog()
    genes[0]["hgnc_id"] = genes[1]["hgnc_id"]
    with pytest.raises(ValueError, match="one-to-one"):
        resolve_gene_partitions(
            {"fit": ["A", "B"], "tune": ["C"], "hold": ["D"]}, genes
        )


def test_pinned_rico_source() -> None:
    """Authenticate the exact source and reject a single changed byte."""
    data = (ROOT / "config/rico_gene_partitions.json").read_bytes()
    split = read_rico_partitions(data)
    assert (len(split["fit"]), len(split["tune"]), len(split["hold"])) == (
        1703,
        82,
        272,
    )
    assert len(set(split["fit"] + split["tune"] + split["hold"])) == 2057
    with pytest.raises(ValueError, match="pinned declaration"):
        read_rico_partitions(data[:-1] + bytes([data[-1] ^ 1]))
