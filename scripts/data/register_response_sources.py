"""Register the previously verified normalized atlas and response panel.

Recover the exact source bytes identified in config/response_sources.json to
inputs/response_sources/ before running from the repository root::

    uv run python scripts/data/register_response_sources.py
"""

from viper import execution
from viper.authoring import input, plan, stage
from viper.outputs import output
from viper.roles import DataRole

from bami.data.response_sources import register_response_sources

# 1. Bind the preserved BAMI source bytes and their original provenance.
inputs = {
    "source_manifest": input(
        "source_manifest", path="config/response_sources.json", data_role=DataRole.TRAIN
    ),
    **{
        name: input(
            name, path=f"inputs/response_sources/{filename}", data_role=DataRole.TRAIN
        )
        for name, filename in (
            ("slim_atlas", "slim_atlas.h5ad"),
            ("response_panel", "response_panel.json"),
        )
    },
}

# 2. Publish the unchanged normalized values, gene panel and aligned inventory.
sources = stage(
    register_response_sources,
    stage_id="register_response_sources",
    inputs=inputs,
    outputs={
        "slim_atlas": output(relative_path="slim_atlas.h5ad", data_role=DataRole.TRAIN),
        "response_panel": output(
            relative_path="response_panel.json", data_role=DataRole.TRAIN
        ),
        "response_inventory": output(
            relative_path="response_inventory.json", data_role=DataRole.TRAIN
        ),
    },
)

# 3. Run the exact-byte registration and print its saved run path.
result = execution.run(
    plan(stage=sources, framework="numpy", output="response_inventory")
)
print(result.path)
