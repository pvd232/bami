"""Register exact existing BAMI response inputs under current VIPER references."""

import hashlib
import json
from pathlib import Path
from typing import TypedDict

import numpy as np
from pydantic import TypeAdapter
from viper.artifact_values import Readable
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.atlas import control_mask
from bami.data.fast_h5ad import FastH5ADLoader
from bami.data.gene_panels import GenePanel


class FileIdentity(TypedDict):
    bytes: int
    sha256: str


def publish_exact(source: Readable, output: Path, expected: FileIdentity) -> None:
    """Copy a verified input in bounded chunks while checking its original identity."""
    digest = hashlib.sha256()
    length = 0
    with source.open() as stream, output.open("wb") as destination:
        while block := stream.read(8 * 1024**2):
            length += len(block)
            digest.update(block)
            destination.write(block)
    if length != expected["bytes"] or digest.hexdigest() != expected["sha256"]:
        raise ValueError("Response source differs from the published original")


@build(config=BuildConfig)
def register_response_sources(context: StageContext[BuildConfig]) -> None:
    """Preserve normalized values and the ordered response panel; certify alignment."""
    manifest = json.loads(context.input_file("source_manifest").read_text())
    for name in ("slim_atlas", "response_panel"):
        identity = TypeAdapter(FileIdentity).validate_python(manifest[name])
        publish_exact(context.input_file(name), context.outputs[name], identity)

    panel = TypeAdapter(GenePanel).validate_json(
        context.outputs["response_panel"].read_bytes()
    )
    with (
        context.outputs["slim_atlas"].open("rb") as stream,
        FastH5ADLoader(stream) as atlas,
    ):
        columns = np.asarray(panel["gene_columns"], dtype=np.int32)
        if (
            columns.size != 5000
            or np.unique(columns).size != columns.size
            or np.any(columns < 0)
            or np.any(columns >= atlas.n_vars)
            or np.array_equal(atlas.var_names[columns], panel["gene_ids"]) is False
        ):
            raise ValueError("Response panel and normalized atlas gene axes differ")
        controls = control_mask(atlas)
        genes = atlas.read_obs_column("gene")
        counts = {
            "cells": atlas.n_obs,
            "genes": atlas.n_vars,
            "control_cells": int(controls.sum()),
            "treated_cells": int((~controls).sum()),
            "interventions": int(np.unique(genes[~controls]).size),
            "response_genes": int(columns.size),
        }
    context.outputs["response_inventory"].write_text(
        json.dumps({"source": manifest, **counts}, indent=2) + "\n"
    )
