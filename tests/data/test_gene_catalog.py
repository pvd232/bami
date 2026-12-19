"""Test exact identity resolution and explicit reconciliation decisions."""

import pytest

from bami.data.gene_catalog import HgncRecord, IdentityException, resolve_gene_catalog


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
    assert result[0]["hgnc_id"] == "HGNC:1"
    assert result[0]["ensembl_status"] == "current"


def test_ambiguous_previous_symbol() -> None:
    a = record("HGNC:1", "GENE1", "ENSG00000000001")
    b = record("HGNC:2", "GENE2", "ENSG00000000002")
    a["prev_symbol"] = ["OLD"]
    b["prev_symbol"] = ["OLD"]
    result = resolve_gene_catalog([("OLD", "ENSG00000000002")], [a, b], [])
    assert result[0]["hgnc_id"] == "HGNC:2"
    assert result[0]["resolution_route"] == "ensembl_disambiguated"
    with pytest.raises(ValueError, match="Ambiguous"):
        resolve_gene_catalog([("OLD", "ENSG00000000003")], [a, b], [])


def test_explicit_conflict_requires_exact_owner() -> None:
    a = record("HGNC:1", "GENE1", "ENSG00000000001")
    b = record("HGNC:2", "GENE2", "ENSG00000000002")
    pair = [("GENE1", "ENSG00000000002")]
    with pytest.raises(ValueError, match="Unreviewed"):
        resolve_gene_catalog(pair, [a, b], [])
    exception: IdentityException = {
        "source_label": "GENE1",
        "source_ensembl_id": "ENSG00000000002",
        "hgnc_id": "HGNC:1",
        "ensembl_id": "ENSG00000000001",
        "source_owners": ["HGNC:2"],
    }
    result = resolve_gene_catalog(pair, [a, b], [exception])
    assert result[0]["ensembl_status"] == "reviewed_override"
    exception["source_owners"] = []
    with pytest.raises(ValueError, match="Unreviewed"):
        resolve_gene_catalog(pair, [a, b], [exception])


def test_unused_exception_and_duplicate_canonical_gene() -> None:
    a = record("HGNC:1", "GENE1", "ENSG00000000001")
    a["prev_symbol"] = ["OLD"]
    exception: IdentityException = {
        "source_label": "GENE1",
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
