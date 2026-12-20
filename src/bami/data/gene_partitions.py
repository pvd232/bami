"""Preserve RICO's experimental split and translate its gene identities."""

import hashlib
import json
from typing import Literal, TypedDict

from pydantic import ConfigDict, TypeAdapter, with_config
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.gene_catalog import GeneIdentity, load_gene_catalog

# RICO's pinned model_partition_source.json identifies the original declaration.
RICO_SPLIT_BYTES = 31_295
RICO_SPLIT_SHA256 = "e8ae9a66809fedef05348d29d56529c7887f9b2769185a1c2e944984f7e7b5dc"
# Historical BAMI output, including the final newline. Order is part of identity.
PARTITION_SHA256 = "efaae8ef11526d3906ba48546def9a4316537624166a2bb77ca2f4e139fcc07d"
RICO_SPLIT_COUNTS = (1703, 82, 272)


@with_config(ConfigDict(extra="forbid", strict=True))
class GenePartitions(TypedDict):
    """Ordered gene assignments in one identifier namespace.

    Source lists contain perturbation symbols; the published BAMI lists contain
    canonical HGNC identifiers. Position within each list fixes the model axis.
    """

    fit: list[str]  # Intervention genes eligible for parameter estimation.
    tune: list[str]  # Intervention genes reserved for model selection.
    hold: list[str]  # Intervention genes reserved for comparative evaluation.


@with_config(ConfigDict(extra="forbid", strict=True))
class RicoPartitionSource(TypedDict):
    """Exact structure of RICO's original ordered split declaration."""

    partitions: GenePartitions  # Lists of original perturbation symbols.
    supervised_partition: Literal["fit"]  # Only FIT supplies supervised targets.


def resolve_gene_partitions(
    source: GenePartitions, catalog: list[GeneIdentity]
) -> GenePartitions:
    """Translate each RICO perturbation symbol through the canonical catalog.

    Require unique symbol and HGNC identities and exact, disjoint coverage
    of the catalog. Preserve the source order within FIT, TUNE, and HOLD.
    Reject an unknown symbol, omitted gene, or duplicate assignment.
    """
    by_symbol = {row["perturbation_symbol"]: row["hgnc_id"] for row in catalog}
    if len(by_symbol) != len(catalog) or len(set(by_symbol.values())) != len(catalog):
        raise ValueError("Catalog identities must be one-to-one")

    declared = source["fit"] + source["tune"] + source["hold"]
    if any(not source[name] for name in ("fit", "tune", "hold")):
        raise ValueError("Every partition must contain a gene")
    if len(declared) != len(set(declared)):
        raise ValueError("Duplicate intervention assignment")
    missing = set(by_symbol) - set(declared)
    extra = set(declared) - set(by_symbol)
    if missing or extra:
        raise ValueError(
            f"Partition coverage differs from catalog: missing={sorted(missing)}, extra={sorted(extra)}"
        )

    return {
        "fit": [by_symbol[symbol] for symbol in source["fit"]],
        "tune": [by_symbol[symbol] for symbol in source["tune"]],
        "hold": [by_symbol[symbol] for symbol in source["hold"]],
    }


def read_rico_partitions(contents: bytes) -> GenePartitions:
    """Authenticate RICO's exact original bytes and decode the supervised split."""
    if (
        len(contents) != RICO_SPLIT_BYTES
        or hashlib.sha256(contents).hexdigest() != RICO_SPLIT_SHA256
    ):
        raise ValueError("RICO partition source differs from the pinned declaration")
    source = TypeAdapter(RicoPartitionSource).validate_json(contents)
    partitions = source["partitions"]
    if (
        tuple(len(partitions[name]) for name in ("fit", "tune", "hold"))
        != RICO_SPLIT_COUNTS
    ):
        raise ValueError("Unexpected RICO partition counts")
    return partitions


@build(config=BuildConfig)
def build_gene_partitions(context: StageContext[BuildConfig]) -> None:
    """Publish RICO's original split bytes and ordered HGNC intervention lists.

    VIPER inputs:
        rico_partition_source: Original RICO JSON, whose digest is pinned above.
        gene_catalog: Authenticated two-field BAMI gene catalog.

    VIPER outputs:
        rico_partition_source: Exact original declaration for future replays.
        gene_partitions: Canonical HGNC lists in the original model row order.
    """
    source_bytes = context.input_file("rico_partition_source").read_bytes()
    source = read_rico_partitions(source_bytes)
    catalog = load_gene_catalog(context.input_file("gene_catalog").read_bytes())
    partitions = resolve_gene_partitions(source, catalog)
    payload = (json.dumps(partitions, indent=2, allow_nan=False) + "\n").encode()
    if hashlib.sha256(payload).hexdigest() != PARTITION_SHA256:
        raise ValueError("HGNC assignments differ from the historical split")
    context.outputs["rico_partition_source"].write_bytes(source_bytes)
    context.outputs["gene_partitions"].write_bytes(payload)
