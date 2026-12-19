"""Resolve atlas intervention genes against the pinned HGNC catalog."""

import json
import re
from collections import defaultdict
from typing import Literal, NotRequired, TypedDict

from pydantic import Field, TypeAdapter
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.fast_h5ad import FastH5ADLoader


class HgncRecord(TypedDict):
    """Relevant original HGNC fields."""

    hgnc_id: str
    symbol: str
    status: Literal["Approved"]
    locus_type: str
    ensembl_gene_id: NotRequired[str]
    prev_symbol: NotRequired[list[str]]
    alias_symbol: NotRequired[list[str]]
    uniprot_ids: NotRequired[list[str]]


class IdentityException(TypedDict):
    """One explicitly authorized historical identifier discrepancy."""

    source_label: str
    source_ensembl_id: str
    hgnc_id: str
    ensembl_id: str | None
    source_owners: list[str]


ResolutionRoute = Literal[
    "approved_symbol",
    "previous_symbol",
    "alias_symbol",
    "ensembl_disambiguated",
]
EnsemblStatus = Literal["current", "historical", "reviewed_override"]


class GeneIdentity(TypedDict):
    """One canonical intervention gene."""

    source_label: str
    source_ensembl_id: str
    hgnc_id: str
    symbol: str
    ensembl_id: str | None
    locus_type: str
    uniprot_ids: list[str]
    resolution_route: ResolutionRoute
    ensembl_status: EnsemblStatus


class GeneCatalogConfig(BuildConfig):
    expected_genes: int = Field(default=2057, gt=0)


def _read_target_pairs(atlas: FastH5ADLoader) -> list[tuple[str, str]]:
    """Extract unique intervention labels and versionless Ensembl IDs."""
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
) -> tuple[HgncRecord, ResolutionRoute]:
    """Resolve a source label against HGNC symbol evidence."""
    if label in approved:
        return approved[label], "approved_symbol"

    indexes: tuple[tuple[dict[str, list[HgncRecord]], ResolutionRoute], ...] = (
        (previous, "previous_symbol"),
        (aliases, "alias_symbol"),
    )

    # Historical names and aliases may have multiple candidates.
    for index, route in indexes:
        candidates = index.get(label, [])
        if len(candidates) == 1:
            return candidates[0], route
        if len(candidates) > 1:
            # Use the independent Ensembl identifier to resolve ambiguity.
            matches = [
                record
                for record in candidates
                if record.get("ensembl_gene_id") == ensembl_id
            ]
            if len(matches) == 1:
                return matches[0], "ensembl_disambiguated"
            raise ValueError(f"Ambiguous HGNC identity: {label}")

    raise ValueError(f"Unresolved intervention: {label}")


def resolve_gene_catalog(
    pairs: list[tuple[str, str]],
    records: list[HgncRecord],
    exceptions: list[IdentityException],
) -> list[GeneIdentity]:
    """Resolve every intervention to one canonical HGNC identity."""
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
        (e["source_label"], e["source_ensembl_id"]): e for e in exceptions
    }
    if len(exception_index) != len(exceptions):
        raise ValueError("Duplicate identity exceptions")

    catalog: list[GeneIdentity] = []
    used_exceptions: set[tuple[str, str]] = set()
    for label, source_id in pairs:
        record, route = _resolve_symbol(label, source_id, approved, previous, aliases)

        hgnc_id = record["hgnc_id"]
        canonical_id = record.get("ensembl_gene_id")
        owners = ensembl_owners.get(source_id, set())
        status: EnsemblStatus

        # Independent confirmation through the current Ensembl identity.
        if source_id == canonical_id and owners == {hgnc_id}:
            status = "current"
        else:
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
            status = "reviewed_override" if owners else "historical"
            used_exceptions.add(key)

        # Preserve original identity, canonical identity, and evidence.
        catalog.append(
            {
                "source_label": label,
                "source_ensembl_id": source_id,
                "hgnc_id": hgnc_id,
                "symbol": record["symbol"],
                "ensembl_id": canonical_id,
                "locus_type": record["locus_type"],
                "uniprot_ids": sorted(set(record.get("uniprot_ids", []))),
                "resolution_route": route,
                "ensembl_status": status,
            }
        )

    # Require exactly one row per canonical gene and reject stale exceptions.
    if len({g["hgnc_id"] for g in catalog}) != len(catalog):
        raise ValueError("Multiple interventions resolve to the same HGNC gene")
    if used_exceptions != set(exception_index):
        raise ValueError("Some reviewed identity exceptions were unused")
    return catalog


@build(config=GeneCatalogConfig)
def build_gene_catalog(context: StageContext[GeneCatalogConfig]) -> None:
    """Build the canonical intervention gene catalog from verified sources."""
    # 1. Extract the intervention identity universe from the saved atlas.
    with (
        context.input_file("slim_atlas").open() as stream,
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
    context.outputs["gene_catalog"].write_text(
        json.dumps(catalog, indent=2, allow_nan=False)
    )
