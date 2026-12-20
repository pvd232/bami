"""Test exact identity resolution and explicit reconciliation decisions."""

import json

import pytest

from bami.data.gene_catalog import (
    HgncRecord,
    IdentityException,
    load_gene_catalog,
    resolve_gene_catalog,
)


def record(hgnc_id: str, symbol: str, ensembl_id: str) -> HgncRecord:
    return {
        "hgnc_id": hgnc_id,
        "symbol": symbol,
        "status": "Approved",
        "locus_type": "gene with protein product",
        "ensembl_gene_id": ensembl_id,
    }


def test_current_identity() -> None:
    hgnc = record("HGNC:1", "GENE", "ENSG00000000001")
    result = resolve_gene_catalog([("GENE", "ENSG00000000001")], [hgnc], [])
    assert result == [{"perturbation_symbol": "GENE", "hgnc_id": "HGNC:1"}]


def test_ambiguous_previous_symbol() -> None:
    a = record("HGNC:1", "GENE1", "ENSG00000000001")
    b = record("HGNC:2", "GENE2", "ENSG00000000002")
    a["prev_symbol"] = ["OLD"]
    b["prev_symbol"] = ["OLD"]
    result = resolve_gene_catalog([("OLD", "ENSG00000000002")], [a, b], [])
    assert result == [{"perturbation_symbol": "OLD", "hgnc_id": "HGNC:2"}]
    with pytest.raises(ValueError, match="Ambiguous"):
        resolve_gene_catalog([("OLD", "ENSG00000000003")], [a, b], [])


def test_explicit_conflict_requires_exact_owner() -> None:
    a = record("HGNC:1", "GENE1", "ENSG00000000001")
    b = record("HGNC:2", "GENE2", "ENSG00000000002")
    pair = [("GENE1", "ENSG00000000002")]
    with pytest.raises(ValueError, match="Unreviewed"):
        resolve_gene_catalog(pair, [a, b], [])
    exception: IdentityException = {
        "perturbation_symbol": "GENE1",
        "source_ensembl_id": "ENSG00000000002",
        "hgnc_id": "HGNC:1",
        "ensembl_id": "ENSG00000000001",
        "source_owners": ["HGNC:2"],
    }
    result = resolve_gene_catalog(pair, [a, b], [exception])
    assert result == [{"perturbation_symbol": "GENE1", "hgnc_id": "HGNC:1"}]
    exception["source_owners"] = []
    with pytest.raises(ValueError, match="Unreviewed"):
        resolve_gene_catalog(pair, [a, b], [exception])


def test_unused_exception_and_duplicate_canonical_gene() -> None:
    a = record("HGNC:1", "GENE1", "ENSG00000000001")
    a["prev_symbol"] = ["OLD"]
    exception: IdentityException = {
        "perturbation_symbol": "GENE1",
        "source_ensembl_id": "ENSG00000000002",
        "hgnc_id": "HGNC:1",
        "ensembl_id": "ENSG00000000001",
        "source_owners": [],
    }
    with pytest.raises(ValueError, match="unused"):
        resolve_gene_catalog([("GENE1", "ENSG00000000001")], [a], [exception])
    with pytest.raises(ValueError, match="same HGNC gene"):
        resolve_gene_catalog(
            [("GENE1", "ENSG00000000001"), ("OLD", "ENSG00000000001")], [a], []
        )


def test_reviewed_historical_identity() -> None:
    """Retain the reviewed continuation when the historical ID has no owner."""
    a = record("HGNC:1", "GENE", "ENSG00000000001")
    pair = [("GENE", "ENSG00000000002")]
    exception: IdentityException = {
        "perturbation_symbol": "GENE",
        "source_ensembl_id": "ENSG00000000002",
        "hgnc_id": "HGNC:1",
        "ensembl_id": "ENSG00000000001",
        "source_owners": [],
    }
    with pytest.raises(ValueError, match="Unreviewed"):
        resolve_gene_catalog(pair, [a], [])
    assert resolve_gene_catalog(pair, [a], [exception]) == [
        {"perturbation_symbol": "GENE", "hgnc_id": "HGNC:1"}
    ]


def test_reduced_catalog_round_trip() -> None:
    """The persisted artifact contains exactly the two ordered identity fields."""
    catalog = [
        {"perturbation_symbol": "A", "hgnc_id": "HGNC:2"},
        {"perturbation_symbol": "B", "hgnc_id": "HGNC:1"},
    ]
    assert load_gene_catalog(json.dumps(catalog).encode()) == catalog


@pytest.mark.parametrize(
    "catalog",
    [
        [
            {
                "perturbation_symbol": "A",
                "hgnc_id": "HGNC:1",
                "ensembl_id": "ENSG00000000001",
            }
        ],
        [{"perturbation_symbol": "A", "hgnc_id": "ENSG00000000001"}],
        [{"perturbation_symbol": "", "hgnc_id": "HGNC:1"}],
        [{"perturbation_symbol": "A"}],
        [{"perturbation_symbol": 1, "hgnc_id": "HGNC:1"}],
        [
            {"perturbation_symbol": "B", "hgnc_id": "HGNC:1"},
            {"perturbation_symbol": "A", "hgnc_id": "HGNC:2"},
        ],
        [
            {"perturbation_symbol": "A", "hgnc_id": "HGNC:1"},
            {"perturbation_symbol": "A", "hgnc_id": "HGNC:2"},
        ],
        [
            {"perturbation_symbol": "A", "hgnc_id": "HGNC:1"},
            {"perturbation_symbol": "B", "hgnc_id": "HGNC:1"},
        ],
    ],
)
def test_reject_invalid_catalog(catalog: list[dict[str, object]]) -> None:
    """Reject legacy fields, malformed identifiers, duplicate rows, and reordered labels."""
    with pytest.raises(ValueError):
        load_gene_catalog(json.dumps(catalog).encode())
