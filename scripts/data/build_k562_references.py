"""Build reference tables from a completed K562 download run.

Run from the repository root::

    uv run python scripts/data/build_k562_references.py \
        01MA6ZK7V5QJPV6AQG3YG7HPPH
"""

from argparse import ArgumentParser

from viper import artifact, execution
from viper.authoring import plan, stage
from viper.outputs import output
from viper.roles import DataRole

from bami.data.k562_reference_tables import build_k562_reference_tables

# 1. Identify the authenticated source download run.
parser = ArgumentParser()
parser.add_argument("download_run")
args = parser.parse_args()


# 2. Resolve each workbook by its original artifact name.
reference_stage = stage(
    build_k562_reference_tables,
    stage_id="build_k562_reference_tables",
    inputs={
        "dixit_states": artifact(args.download_run, "dixit_states"),
        "pulver_chronogram": artifact(args.download_run, "pulver_chronogram"),
    },
    outputs={
        "dixit_enrichment": output(
            relative_path="dixit_enrichment.csv",
            data_role=DataRole.BENCHMARK,
        ),
        "pulver_rhythmicity": output(
            relative_path="pulver_rhythmicity.csv",
            data_role=DataRole.BENCHMARK,
        ),
    },
)


# 3. Execute and publish the derived reference tables.
result = execution.run(
    plan(
        stage=reference_stage,
        output="dixit_enrichment",
        framework="numpy",
    )
)

print(result.path)
