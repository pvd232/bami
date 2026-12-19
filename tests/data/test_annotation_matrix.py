"""Check membership projection and vocabulary identity on small synthetic inputs."""

import numpy as np
import pytest

from bami.data.annotation_matrix import (
    UNIPROT_COLUMNS,
    AnnotationTerm,
    HgncAnnotationRecord,
    build_binary_matrix,
    collect_gene_memberships,
    parse_uniprot,
)
from bami.data.gene_catalog import GeneIdentity


def _chunk(*rows: tuple[str, ...]) -> str:
    """Encode complete seven-column TSV rows including the unused domain fields."""
    return "\n".join("\t".join(row) for row in (UNIPROT_COLUMNS, *rows))


def _gene(
    identifier: int,
    accessions: list[str],
    locus_type: str = "gene with protein product",
) -> tuple[GeneIdentity, HgncAnnotationRecord]:
    """Create matching catalog and HGNC records with a stable canonical identity."""
    hgnc_id = f"HGNC:{identifier}"
    ensembl_id = f"ENSG{identifier:011d}"
    symbol = f"G{identifier}"
    gene: GeneIdentity = {
        "source_label": symbol,
        "source_ensembl_id": ensembl_id,
        "hgnc_id": hgnc_id,
        "symbol": symbol,
        "ensembl_id": ensembl_id,
        "locus_type": locus_type,
        "uniprot_ids": accessions,
        "resolution_route": "approved_symbol",
        "ensembl_status": "current",
    }
    record: HgncAnnotationRecord = {
        "hgnc_id": hgnc_id,
        "symbol": symbol,
        "status": "Approved",
        "locus_type": locus_type,
        "ensembl_gene_id": ensembl_id,
        "uniprot_ids": accessions,
    }
    return gene, record


def test_union_projection_and_empty_row() -> None:
    """Union protein annotations, retain common keywords and nonprotein rows."""
    g1, r1 = _gene(1, ["P1", "P2"])
    g2, r2 = _gene(2, ["P3"], "pseudogene")
    g3, r3 = _gene(3, ["P4"])
    r1["gene_group_id"] = [2]
    r1["gene_group"] = ["Group 2"]
    proteins = parse_uniprot(
        [
            _chunk(
                (
                    "P1",
                    "ATP binding [GO:0005524]",
                    "",
                    "",
                    "Common",
                    "PF00001",
                    "IPR000001",
                ),
                (
                    "P2",
                    "ATP binding [GO:0005524]",
                    "repair [GO:0006281]",
                    "",
                    "Common",
                    "",
                    "",
                ),
                ("P4", "", "", "nucleus [GO:0005634]", "Common", "", ""),
            )
        ]
    )
    memberships = collect_gene_memberships([g1, g2, g3], [r1, r2, r3], proteins)
    matrix, terms = build_binary_matrix(memberships)
    assert [term.identifier for term in terms] == [
        "HGNC_GROUP:2",
        "GO:0005524",
        "GO:0006281",
        "GO:0005634",
        "KW:Common",
    ]
    assert matrix.dtype == np.bool_
    np.testing.assert_array_equal(
        matrix,
        [
            [True, True, True, False, True],
            [False] * 5,
            [False, False, False, True, True],
        ],
    )


def test_repeated_accession_and_malformed_go() -> None:
    """Reject repeated rows and ambiguous GO identifiers at TSV parsing."""
    chunk = _chunk(("P1", "", "", "", "", "", ""))
    with pytest.raises(ValueError, match="repeated"):
        parse_uniprot([chunk, chunk])
    with pytest.raises(ValueError, match="Malformed GO"):
        parse_uniprot([_chunk(("P1", "ATP binding", "", "", "", "", ""))])


def test_unexpected_header_and_row_length() -> None:
    """Reject reordered columns and incomplete provider records."""
    with pytest.raises(ValueError, match="columns"):
        parse_uniprot(["Entry\tKeywords\nP1\tCommon"])
    with pytest.raises(ValueError, match="Malformed UniProt TSV row"):
        parse_uniprot([_chunk(("P1", ""))])


def test_missing_and_extra_accessions() -> None:
    """Require exact correspondence between eligible genes and returned proteins."""
    gene, record = _gene(1, ["P1"])
    with pytest.raises(ValueError, match="missing"):
        collect_gene_memberships([gene], [record], {})
    with pytest.raises(ValueError, match="extra"):
        collect_gene_memberships([gene], [record], {"P1": set(), "P2": set()})


def test_conflicting_group_and_catalog() -> None:
    """Reject positionally inconsistent groups and altered canonical identities."""
    gene, record = _gene(1, [])
    record["gene_group_id"] = [2]
    with pytest.raises(ValueError, match="IDs and names"):
        collect_gene_memberships([gene], [record], {})
    record["gene_group"] = ["Group 2"]
    record["symbol"] = "OTHER"
    with pytest.raises(ValueError, match="Catalog and HGNC"):
        collect_gene_memberships([gene], [record], {})


def test_conflicting_annotation_definitions() -> None:
    """Reject one column ID supplied with conflicting names or namespaces."""
    a = AnnotationTerm("GO:0005524", "ATP binding", "go_mf")
    b = AnnotationTerm("GO:0005524", "Other name", "go_mf")
    c = AnnotationTerm("GO:0005524", "ATP binding", "go_cc")
    for conflict in (b, c):
        with pytest.raises(ValueError, match="Conflicting definitions"):
            build_binary_matrix([{a}, {conflict}])
