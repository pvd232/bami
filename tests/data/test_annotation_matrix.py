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
        "perturbation_symbol": symbol,
        "hgnc_id": hgnc_id,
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
    """Reject unpaired group arrays and a missing canonical gene in HGNC."""
    gene, record = _gene(1, [])
    record["gene_group_id"] = [2]
    with pytest.raises(ValueError, match="IDs and names"):
        collect_gene_memberships([gene], [record], {})
    record["gene_group"] = ["Group 2"]
    record["hgnc_id"] = "HGNC:9"
    with pytest.raises(ValueError, match="Missing HGNC record"):
        collect_gene_memberships([gene], [record], {})


def test_conflicting_annotation_definitions() -> None:
    """Reject one column ID supplied with conflicting names or namespaces."""
    a = AnnotationTerm("GO:0005524", "ATP binding", "go_mf")
    b = AnnotationTerm("GO:0005524", "Other name", "go_mf")
    c = AnnotationTerm("GO:0005524", "ATP binding", "go_cc")
    for conflict in (b, c):
        with pytest.raises(ValueError, match="Conflicting definitions"):
            build_binary_matrix([{a}, {conflict}])


def test_catalog_order_and_direct_hgnc_lookup() -> None:
    """HGNC supplies the attributes; only catalog order fixes the matrix rows."""
    g1, r1 = _gene(1, [])
    g2, r2 = _gene(2, ["P2"])
    r1["gene_group_id"] = [3]
    r1["gene_group"] = ["Group 3"]
    protein_term = AnnotationTerm("GO:0005524", "ATP binding", "go_mf")
    memberships = collect_gene_memberships([g2, g1], [r1, r2], {"P2": {protein_term}})
    assert memberships == [
        {protein_term},
        {AnnotationTerm("HGNC_GROUP:3", "Group 3", "hgnc_group")},
    ]


def test_authoring_binds_the_same_hgnc_source(monkeypatch: pytest.MonkeyPatch) -> None:
    """Inspect the stage graph without resolving remote artifacts or executing data."""
    from viper.authoring import ExternalInputDraft, StageDraftOutputRef, input
    from viper.roles import DataRole

    from scripts.data import build_annotation_matrix as runner

    def mock_artifact(run: str, name: str) -> ExternalInputDraft:
        return input(name, path=f"inputs/{run}/{name}", data_role=DataRole.TRAIN)

    monkeypatch.setattr(runner, "artifact", mock_artifact)
    study = runner.declare_annotation_prior("atlas", "annotations")
    stages = study.variants["baseline"].stages
    catalog = stages["build_gene_catalog"]
    matrix = stages["build_annotation_matrix"]
    assert (
        catalog.spec.inputs["hgnc_complete_set"]
        == matrix.spec.inputs["hgnc_complete_set"]
    )
    link = matrix.spec.inputs["gene_catalog"]
    assert isinstance(link, StageDraftOutputRef)
    assert link.producer is catalog
    assert link.output_name == "gene_catalog"
    checker = stages["build_annotation_checker"]
    checker_link = matrix.spec.inputs["annotation_checker"]
    assert isinstance(checker_link, StageDraftOutputRef)
    assert checker_link.producer is checker
    assert checker_link.output_name == "annotation_checker"
