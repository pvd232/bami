"""Construct the binary gene-by-annotation matrix used as the Hopfield prior.

Let G be the ordered intervention genes and S(g) the set of recorded
annotations for gene g. The vocabulary T is the union of these sets.
The matrix entry A[i, j] is true exactly when T[j] belongs to S(G[i]).

HGNC groups describe genes directly. GO terms and UniProt keywords
describe gene products; their memberships are projected onto genes
using the accession associations in HGNC. A gene associated with several
proteins receives the union of their annotations.

False means that membership is absent from these pinned source files.
It does not assert biological absence. All observed terms are retained,
including common keywords. There is no ancestor expansion, weighting,
response supervision, or use of Pfam or InterPro in this prior.
"""

import csv
import io
import json
import re
from collections import Counter
from dataclasses import dataclass
from typing import Literal, NotRequired

import numpy as np
from numpy.typing import NDArray
from pydantic import Field, TypeAdapter
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.annotation_checker import verify_candidate
from bami.data.gene_catalog import GeneIdentity, HgncRecord, load_gene_catalog

# HGNC groups classify genes. The remaining families describe attributes
# of proteins, assigned to genes through their associated UniProt accessions.
AnnotationFamily = Literal[
    "hgnc_group",  # HGNC-curated gene group.
    "go_mf",  # Molecular activity performed by a gene product.
    "go_bp",  # Biological process involving a gene product.
    "go_cc",  # Cellular location or structure of a gene product.
    "keyword",  # Controlled descriptive term assigned by UniProt.
]

# This ordering fixes the five blocks of columns in the persisted matrix.
FAMILIES: tuple[AnnotationFamily, ...] = (
    "hgnc_group",
    "go_mf",
    "go_bp",
    "go_cc",
    "keyword",
)
GO_FAMILIES: tuple[AnnotationFamily, ...] = ("go_mf", "go_bp", "go_cc")

UNIPROT_INPUTS = tuple(f"uniprot_chunk_{i:03d}" for i in range(33))
UNIPROT_COLUMNS = (
    "Entry",
    "Gene Ontology (molecular function)",
    "Gene Ontology (biological process)",
    "Gene Ontology (cellular component)",
    "Keywords",
    "Pfam",
    "InterPro",
)


@dataclass(frozen=True, slots=True)
class AnnotationTerm:
    """One distinct biological attribute, corresponding to a matrix column.

    The identifier establishes column identity. The label is the name
    printed in the source file. The family identifies its source vocabulary
    or, for GO, the ontology namespace. Frozen terms can be used in sets
    to collapse repeated observations of the same membership.
    """

    identifier: str  # HGNC_GROUP:<id>, GO:<7 digits>, or KW:<source label>.
    label: str  # Human-readable gene-group, GO, or keyword label.
    family: AnnotationFamily


class HgncAnnotationRecord(HgncRecord):
    """HGNC gene record with the two parallel gene-group arrays."""

    gene_group_id: NotRequired[list[int]]  # Stable HGNC gene-group IDs.
    gene_group: NotRequired[list[str]]  # Names in matching positional order.


class AnnotationMatrixConfig(BuildConfig):
    """Integrity checks for the pinned K562 gene catalog and source files."""

    expected_genes: int = Field(
        default=2057, gt=0, description="Number of intervention gene rows."
    )
    expected_family_counts: tuple[int, int, int, int, int] = Field(
        default=(676, 1279, 3372, 977, 462),
        description="Observed column counts in FAMILIES order.",
    )
    expected_memberships: int = Field(
        default=62177, ge=0, description="Observed distinct gene-term pairs."
    )
    expected_empty_genes: int = Field(
        default=5, ge=0, description="Genes with zero recorded memberships."
    )


def parse_uniprot(chunks: list[str]) -> dict[str, set[AnnotationTerm]]:
    """Parse GO terms and keywords from the original UniProt TSV files.

    Args:
        chunks: Decoded complete TSV contents, one string per download.

    Returns:
        A mapping from the primary UniProt accession in Entry to the set
        of recorded GO and keyword terms. Empty fields contribute no terms.

    Raises:
        ValueError: Unexpected columns, malformed row or GO term, or
            repeated accession across the files.
    """
    proteins: dict[str, set[AnnotationTerm]] = {}
    for chunk in chunks:
        reader = csv.reader(io.StringIO(chunk), delimiter="\t", strict=True)
        if tuple(next(reader, [])) != UNIPROT_COLUMNS:
            raise ValueError("Unexpected UniProt TSV columns")

        for row in reader:
            if len(row) != len(UNIPROT_COLUMNS):
                raise ValueError("Malformed UniProt TSV row")
            accession = row[0]
            if not accession or accession != accession.strip() or accession in proteins:
                raise ValueError(f"Invalid or repeated UniProt accession: {accession}")

            terms: set[AnnotationTerm] = set()

            # GO fields encode entries as "name [GO:0000000]". Preserve the
            # stable GO ID separately from its descriptive source label.
            for family, field in zip(GO_FAMILIES, row[1:4], strict=True):
                for value in field.split(";"):
                    value = value.strip()
                    if not value:
                        continue
                    match = re.fullmatch(r"(.+?)\s*\[(GO:\d{7})\]", value)
                    if match is None:
                        raise ValueError(f"Malformed GO term for {accession}: {value}")
                    label, identifier = match.groups()
                    if not label.strip():
                        raise ValueError(f"Empty GO label for {accession}: {value}")
                    terms.add(AnnotationTerm(identifier, label.strip(), family))

            # The original TSV supplies keyword labels rather than keyword
            # accessions. KW: separates these snapshot-local column IDs from GO.
            for keyword in row[4].split(";"):
                if keyword := keyword.strip():
                    terms.add(AnnotationTerm(f"KW:{keyword}", keyword, "keyword"))

            # Pfam and InterPro are present in the download but excluded from
            # the agreed Hopfield annotation vocabulary.
            proteins[accession] = terms

    return proteins


def collect_gene_memberships(
    catalog: list[GeneIdentity],
    records: list[HgncAnnotationRecord],
    proteins: dict[str, set[AnnotationTerm]],
) -> list[set[AnnotationTerm]]:
    """Project HGNC group and UniProt protein memberships onto intervention genes.

    Args:
        catalog: Canonical intervention mappings in the matrix-row order.
        records: Approved HGNC records from the same pinned JSON snapshot
            used to resolve the catalog. They supply biological attributes.
        proteins: Recorded GO terms and keywords indexed by UniProt accession.

    Returns:
        One annotation set per catalog row, including empty sets for genes
        lacking annotations.

    Raises:
        ValueError: Missing or duplicate gene identities, mismatched protein
            accession coverage, or unpaired HGNC group IDs and names.
    """
    by_id = {record["hgnc_id"]: record for record in records}
    if len(by_id) != len(records):
        raise ValueError("Duplicate HGNC identifiers")
    if len({gene["hgnc_id"] for gene in catalog}) != len(catalog):
        raise ValueError("Duplicate canonical intervention genes")

    # Read every biological attribute from its authoritative HGNC record.
    # Selection preserves the catalog row order.
    selected: list[HgncAnnotationRecord] = []
    for gene in catalog:
        record = by_id.get(gene["hgnc_id"])
        if record is None:
            raise ValueError(f"Missing HGNC record: {gene['hgnc_id']}")
        selected.append(record)

    # Locus classification and protein accession links come from HGNC,
    # rather than duplicated fields in the intervention mapping.
    expected_accessions = {
        accession
        for record in selected
        if record["locus_type"] == "gene with protein product"
        for accession in record.get("uniprot_ids", [])
    }
    if set(proteins) != expected_accessions:
        raise ValueError(
            "UniProt accession coverage differs from HGNC: "
            f"missing={sorted(expected_accessions - set(proteins))}, "
            f"extra={sorted(set(proteins) - expected_accessions)}"
        )

    memberships: list[set[AnnotationTerm]] = []
    for record in selected:
        # HGNC stores IDs and names in two parallel arrays. Join positionally
        # rather than using the group name as its identifier.
        terms: set[AnnotationTerm] = set()
        group_ids = record.get("gene_group_id", [])
        group_names = record.get("gene_group", [])
        if len(group_ids) != len(group_names):
            raise ValueError(f"HGNC group IDs and names differ: {record['hgnc_id']}")
        for group_id, label in zip(group_ids, group_names, strict=True):
            if group_id <= 0 or not label.strip():
                raise ValueError(f"Invalid HGNC gene group: {group_id}, {label}")
            terms.add(AnnotationTerm(f"HGNC_GROUP:{group_id}", label, "hgnc_group"))

        # Set union gives one membership per gene and term even when several
        # associated proteins contribute the same annotation.
        if record["locus_type"] == "gene with protein product":
            for accession in record.get("uniprot_ids", []):
                terms.update(proteins[accession])

        memberships.append(terms)

    return memberships


def build_binary_matrix(
    memberships: list[set[AnnotationTerm]],
) -> tuple[NDArray[np.bool_], tuple[AnnotationTerm, ...]]:
    """Encode the observed gene-term relation as a dense Boolean matrix.

    Args:
        memberships: Annotation sets, ordered by intervention gene.

    Returns:
        Matrix of shape (number of genes, number of distinct observed terms)
        and the column terms, sorted first by family and then by identifier.

    Raises:
        ValueError: A single identifier has conflicting labels or families.

    Every observed term receives a column, regardless of membership frequency.
    """
    vocabulary: dict[str, AnnotationTerm] = {}
    for terms in memberships:
        for term in terms:
            previous = vocabulary.setdefault(term.identifier, term)
            if previous != term:
                raise ValueError(f"Conflicting definitions for {term.identifier}")

    rank = {family: index for index, family in enumerate(FAMILIES)}
    columns = tuple(
        sorted(
            vocabulary.values(), key=lambda term: (rank[term.family], term.identifier)
        )
    )
    column_index = {term.identifier: index for index, term in enumerate(columns)}

    # One bit of biological membership per gene-term coordinate. NumPy stores
    # each bool as one byte; the compressed NPZ exploits the sparse pattern.
    matrix = np.zeros((len(memberships), len(columns)), dtype=np.bool_)
    for row, terms in enumerate(memberships):
        for term in terms:
            matrix[row, column_index[term.identifier]] = True

    return matrix, columns


@build(config=AnnotationMatrixConfig)
def build_annotation_matrix(context: StageContext[AnnotationMatrixConfig]) -> None:
    """Build and publish the complete K562 gene-by-annotation prior.

    VIPER inputs:
        gene_catalog: Ordered JSON array of canonical intervention genes.
        hgnc_complete_set: Original HGNC JSON.
        uniprot_chunk_000 through uniprot_chunk_032: Original UniProt TSVs.
        annotation_decoder: Isolated NPY/NPZ serialization decoder.
        annotation_checker: Compiled, kernel-replayed Lean executable.

    VIPER output:
        annotation_matrix: Compressed NPZ with five arrays:
            matrix: bool, (genes, terms); observed membership indicators.
            hgnc_ids: Unicode, (genes,); ordered canonical row identifiers.
            annotation_ids: Unicode, (terms,); ordered unique column IDs.
            annotation_labels: Unicode, (terms,); source column labels.
            annotation_families: Unicode, (terms,); column families.

    Raise ValueError if identity, vocabulary, or membership checks fail.
    """
    # 1. Bind the intervention universe and its canonical row ordering.
    catalog_bytes = context.input_file("gene_catalog").read_bytes()
    catalog = load_gene_catalog(catalog_bytes)
    if len(catalog) != context.config.expected_genes:
        raise ValueError("Unexpected intervention gene count")

    # 2. Decode the gene and protein attribute records from pinned files.
    hgnc_bytes = context.input_file("hgnc_complete_set").read_bytes()
    response = json.loads(hgnc_bytes)
    records = TypeAdapter(list[HgncAnnotationRecord]).validate_python(
        response["response"]["docs"]
    )
    chunks = [context.input_file(name).read_bytes() for name in UNIPROT_INPUTS]
    proteins = parse_uniprot([chunk.decode("utf-8") for chunk in chunks])

    # 3. Project protein annotations onto genes and encode observed membership.
    memberships = collect_gene_memberships(catalog, records, proteins)
    matrix, columns = build_binary_matrix(memberships)

    # 4. Compare structural counts with the independent raw-source inventory.
    counts = Counter(term.family for term in columns)
    if (
        tuple(counts[family] for family in FAMILIES)
        != context.config.expected_family_counts
    ):
        raise ValueError(f"Unexpected annotation family counts: {dict(counts)}")
    if np.count_nonzero(matrix) != context.config.expected_memberships:
        raise ValueError("Unexpected number of gene-annotation memberships")
    if np.count_nonzero(~matrix.any(axis=1)) != context.config.expected_empty_genes:
        raise ValueError("Unexpected number of genes without recorded annotations")

    # 5. Encode the candidate exactly once. The checker validates the same
    # immutable bytes that VIPER will publish.
    buffer = io.BytesIO()
    np.savez_compressed(
        buffer,
        matrix=matrix,
        hgnc_ids=np.asarray([gene["hgnc_id"] for gene in catalog], dtype=np.str_),
        annotation_ids=np.asarray([term.identifier for term in columns], dtype=np.str_),
        annotation_labels=np.asarray([term.label for term in columns], dtype=np.str_),
        annotation_families=np.asarray(
            [term.family for term in columns], dtype=np.str_
        ),
    )

    payload = buffer.getvalue()
    verify_candidate(
        payload,
        catalog=catalog_bytes,
        hgnc=hgnc_bytes,
        uniprot=chunks,
        decoder=context.input_file("annotation_decoder").read_bytes(),
        checker=context.input_file("annotation_checker").read_bytes(),
    )
    context.outputs["annotation_matrix"].write_bytes(payload)
