"""Map K562 intervention labels to canonical HGNC gene identifiers.

The atlas associates each targeted cell with a gene symbol and an Ensembl
gene ID. Symbols and Ensembl IDs can change over time, whereas the pinned
HGNC record supplies the identity used to join HGNC groups and UniProt
protein annotations. Ensembl evidence is validated during resolution. The
published catalog retains only the intervention label and canonical HGNC
identifier; downstream consumers recover attributes from the same snapshot.
"""

import json
import re
from collections import defaultdict
from typing import Annotated, Literal, NotRequired, TypedDict

from pydantic import ConfigDict, Field, TypeAdapter, with_config
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.fast_h5ad import FastH5ADLoader


class HgncRecord(TypedDict):
    """Fields of an approved human gene in the original HGNC JSON."""

    hgnc_id: str  # Stable HGNC gene identifier (HGNC:<number>).
    symbol: str  # Approved gene symbol in the pinned snapshot.
    status: Literal["Approved"]  # HGNC approval status.
    locus_type: str  # HGNC locus classification, e.g. pseudogene.
    ensembl_gene_id: NotRequired[str]  # Current versionless Ensembl gene ID.
    prev_symbol: NotRequired[list[str]]  # Former approved HGNC symbols.
    alias_symbol: NotRequired[list[str]]  # Other names used for this gene.
    uniprot_ids: NotRequired[list[str]]  # Associated UniProt protein accessions.


class IdentityException(TypedDict):
    """One reviewed discrepancy between an atlas gene ID and the HGNC snapshot.

    Each record binds both original identifiers to the chosen HGNC record,
    the current Ensembl identifier, and the complete set of genes that own
    the atlas Ensembl ID in the pinned HGNC snapshot.
    """

    perturbation_symbol: str  # Original intervention label in the atlas.
    source_ensembl_id: str  # Versionless Ensembl ID from the atlas.
    hgnc_id: str  # Reviewed canonical HGNC identity.
    ensembl_id: str | None  # Current HGNC-associated Ensembl ID, if supplied.
    source_owners: list[str]  # HGNC IDs currently assigned the atlas Ensembl ID.


@with_config(ConfigDict(extra="forbid", strict=True))
class GeneIdentity(TypedDict):
    """Canonical association between an atlas intervention and an HGNC gene.

    The perturbation symbol joins to experimental cells. The HGNC identifier joins
    to the authenticated HGNC snapshot, which supplies biological attributes.
    Neither Ensembl evidence nor copies of HGNC fields belong to this interface.
    """

    perturbation_symbol: Annotated[
        str,
        Field(
            min_length=1,
            description="Gene symbol recorded in the perturbation dataset.",
        ),
    ]

    hgnc_id: Annotated[
        str,
        Field(
            pattern=r"^HGNC:[0-9]+$",
            description="Canonical gene identifier used in downstream joins.",
        ),
    ]


class GeneCatalogConfig(BuildConfig):
    """Expected intervention universe for the pinned atlas."""

    expected_genes: int = Field(
        default=2057, gt=0, description="Number of distinct targeted genes."
    )


def _read_target_pairs(atlas: FastH5ADLoader) -> list[tuple[str, str]]:
    """Read unique targeted gene identities in lexicographic label order.

    Non-targeting controls have no intervention gene and are excluded.
    Strip Ensembl version suffixes and require a one-to-one mapping between
    intervention labels and IDs. Raise ValueError for malformed or ambiguous
    identities.
    """
    labels = atlas.read_obs_column("gene")
    source_ids = atlas.read_obs_column("gene_id")
    # Construct one pair per intervention, irrespective of cell count.
    pairs = sorted(
        {
            (str(label), str(gene_id).split(".", 1)[0])
            for label, gene_id in zip(labels, source_ids, strict=True)
            if label != "non-targeting"
        }
    )

    # Require a one-to-one relationship between source labels and IDs.
    if len({label for label, _ in pairs}) != len(pairs):
        raise ValueError("One intervention label has multiple Ensembl IDs")
    if len({gene_id for _, gene_id in pairs}) != len(pairs):
        raise ValueError("One Ensembl ID has multiple intervention labels")

    # Validate the identifier format before attempting resolution.
    for label, gene_id in pairs:
        if not label or re.fullmatch(r"ENSG\d{11}", gene_id) is None:
            raise ValueError(f"Invalid intervention identity: {label}, {gene_id}")
    return pairs


def _resolve_symbol(
    label: str,
    ensembl_id: str,
    approved: dict[str, HgncRecord],
    previous: dict[str, list[HgncRecord]],
    aliases: dict[str, list[HgncRecord]],
) -> HgncRecord:
    """Select an HGNC record using approved, previous, then alias symbols.

    A shared historical name requires exactly one Ensembl-matching candidate.
    Raise ValueError if the label is unresolved or remains ambiguous.
    """
    if label in approved:
        return approved[label]

    # Previous approved names take precedence over alternative symbols.
    # Either namespace may contain a name with multiple candidates.
    for index in (previous, aliases):
        candidates = index.get(label, [])
        if len(candidates) == 1:
            return candidates[0]
        if len(candidates) > 1:
            # Use the independent Ensembl identifier to resolve ambiguity.
            matches = [
                record
                for record in candidates
                if record.get("ensembl_gene_id") == ensembl_id
            ]
            if len(matches) == 1:
                return matches[0]
            raise ValueError(f"Ambiguous HGNC identity: {label}")

    raise ValueError(f"Unresolved intervention: {label}")


def resolve_gene_catalog(
    pairs: list[tuple[str, str]],
    records: list[HgncRecord],
    exceptions: list[IdentityException],
) -> list[GeneIdentity]:
    """Resolve each atlas intervention to a distinct HGNC gene.

    Args:
        pairs: Ordered (atlas symbol, versionless Ensembl ID) pairs.
        records: Approved HGNC records from the pinned database snapshot.
        exceptions: Explicitly reviewed discrepancies in atlas Ensembl IDs.

    Returns:
        Canonical intervention-to-HGNC associations in the same order as pairs.
        Source evidence is validated before projecting to the two-field catalog.

    Raises:
        ValueError: Missing or ambiguous identity, duplicate canonical gene,
            discrepancy outside the reviewed exceptions, or unused exception.
    """
    approved = {record["symbol"]: record for record in records}

    # Require unique canonical HGNC identities and approved symbols.
    if len(approved) != len(records):
        raise ValueError("Duplicate approved HGNC symbols")
    if len({r["hgnc_id"] for r in records}) != len(records):
        raise ValueError("Duplicate HGNC identifiers")

    previous: dict[str, list[HgncRecord]] = defaultdict(list)
    aliases: dict[str, list[HgncRecord]] = defaultdict(list)
    ensembl_owners: dict[str, set[str]] = defaultdict(set)

    # Index every form of identity evidence once.
    for record in records:
        for symbol in set(record.get("prev_symbol", [])):
            previous[symbol].append(record)
        for symbol in set(record.get("alias_symbol", [])):
            aliases[symbol].append(record)
        if ensembl_id := record.get("ensembl_gene_id"):
            ensembl_owners[ensembl_id].add(record["hgnc_id"])

    # Index reviewed exceptions by exact source identity.
    exception_index = {
        (e["perturbation_symbol"], e["source_ensembl_id"]): e for e in exceptions
    }
    if len(exception_index) != len(exceptions):
        raise ValueError("Duplicate identity exceptions")

    catalog: list[GeneIdentity] = []
    used_exceptions: set[tuple[str, str]] = set()
    for label, source_id in pairs:
        record = _resolve_symbol(label, source_id, approved, previous, aliases)

        hgnc_id = record["hgnc_id"]
        canonical_id = record.get("ensembl_gene_id")
        owners = ensembl_owners.get(source_id, set())
        # Independent confirmation through the current Ensembl identity.
        current_identity = source_id == canonical_id and owners == {hgnc_id}
        if not current_identity:
            # Any discrepancy requires an exact authorized exception.
            key = (label, source_id)
            exception = exception_index.get(key)
            if (
                exception is None
                or exception["hgnc_id"] != hgnc_id
                or exception["ensembl_id"] != canonical_id
                or set(exception["source_owners"]) != owners
            ):
                raise ValueError(
                    f"Unreviewed identity discrepancy: {label}, {source_id}"
                )
            used_exceptions.add(key)

        # All resolution evidence has been validated. Publish only the
        # sufficient intervention-to-HGNC association.
        catalog.append({"perturbation_symbol": label, "hgnc_id": hgnc_id})

    # Require exactly one row per canonical gene and reject stale exceptions.
    if len({g["hgnc_id"] for g in catalog}) != len(catalog):
        raise ValueError("Multiple interventions resolve to the same HGNC gene")
    if used_exceptions != set(exception_index):
        raise ValueError("Some reviewed identity exceptions were unused")
    return catalog


def load_gene_catalog(contents: bytes) -> list[GeneIdentity]:
    """Decode the exact canonical JSON schema and validate the ordered axis.

    Args:
        contents: Complete serialized gene catalog.

    Returns:
        Canonical intervention mappings ordered by original atlas label.

    Raises:
        ValueError: Invalid schema, duplicate identifiers, or inconsistent order.
    """
    catalog = TypeAdapter(list[GeneIdentity]).validate_json(contents)
    labels = [row["perturbation_symbol"] for row in catalog]
    hgnc_ids = [row["hgnc_id"] for row in catalog]
    if labels != sorted(labels):
        raise ValueError("Catalog must be ordered by intervention label")
    if len(set(labels)) != len(labels):
        raise ValueError("Duplicate intervention labels")
    if len(set(hgnc_ids)) != len(hgnc_ids):
        raise ValueError("Duplicate canonical HGNC identifiers")
    return catalog


@build(config=GeneCatalogConfig)
def build_gene_catalog(context: StageContext[GeneCatalogConfig]) -> None:
    """Build the ordered HGNC identities used for the annotation matrix rows.

    VIPER inputs:
        atlas: Original K562 H5AD with intervention labels and Ensembl IDs on obs.
        hgnc_complete_set: Original HGNC JSON.
        identity_exceptions: JSON of explicitly reviewed Ensembl discrepancies.

    VIPER output:
        gene_catalog: JSON array with one GeneIdentity per targeted gene,
            sorted by its original intervention label.
    """
    # 1. Read the original observation metadata independently of cell selection.
    with (
        context.input_file("atlas").open() as stream,
        FastH5ADLoader(stream) as atlas,
    ):
        pairs = _read_target_pairs(atlas)

    if len(pairs) != context.config.expected_genes:
        raise ValueError("Unexpected intervention gene count")

    # 2. Read and validate the biological identity records supplied by HGNC.
    response = json.loads(context.input_file("hgnc_complete_set").read_text())
    records = TypeAdapter(list[HgncRecord]).validate_python(
        response["response"]["docs"]
    )

    # 3. Read the explicit identity reconciliation policy.
    exceptions = TypeAdapter(list[IdentityException]).validate_json(
        context.input_file("identity_exceptions").read_bytes()
    )

    # 4. Resolve one canonical identity per intervention.
    catalog = resolve_gene_catalog(pairs, records, exceptions)

    # 5. Publish the ordered catalog for biological annotation construction.
    contents = json.dumps(catalog, indent=2, allow_nan=False).encode("utf-8")
    load_gene_catalog(contents)
    context.outputs["gene_catalog"].write_bytes(contents)
