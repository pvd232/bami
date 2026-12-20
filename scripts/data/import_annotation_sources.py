"""Register the original HGNC JSON and 33 UniProt TSVs as VIPER artifacts.

The HGNC file identifies human genes, gene groups, and protein associations.
The UniProt files supply GO annotations and keywords for the protein accessions.
The pipeline uses the saved VIPER import. This standalone command registers
an existing local copy of the same files using config/annotation_sources.json.

Run from the repository root once the raw files occupy inputs/annotation_sources::

    uv run python scripts/data/import_annotation_sources.py
"""

from pathlib import Path

from viper import execution
from viper.authoring import input, plan, stage
from viper.outputs import output
from viper.roles import DataRole

from bami.data.annotation_sources import (
    import_annotation_sources,
    read_annotation_sources,
)

manifest = Path("config/annotation_sources.json")
sources = read_annotation_sources(manifest)
raw_directory = Path("inputs/annotation_sources")

# 1. Declare the source identities and the original provider files.
inputs = {
    "source_manifest": input(
        "source_manifest", path=manifest.as_posix(), data_role=DataRole.TRAIN
    ),
    **{
        source["name"]: input(
            source["name"],
            path=(raw_directory / source["filename"]).as_posix(),
            data_role=DataRole.TRAIN,
        )
        for source in sources
    },
}

# 2. Declare independent raw artifact outputs and the source manifest.
outputs = {
    "source_manifest": output(
        relative_path="annotation_sources.json", data_role=DataRole.TRAIN
    ),
    **{
        source["name"]: output(
            relative_path=source["filename"], data_role=DataRole.TRAIN
        )
        for source in sources
    },
}

# 3. Verify and publish the source bytes, then print the saved run path.
source_stage = stage(
    import_annotation_sources,
    stage_id="import_annotation_sources",
    inputs=inputs,
    outputs=outputs,
)
result = execution.run(
    plan=plan(stage=source_stage, framework="numpy", output="source_manifest")
)
print(result.path)
