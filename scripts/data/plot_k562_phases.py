"""Publish the heatmap from a completed phase-enrichment run."""

from argparse import ArgumentParser

from viper import artifact, execution
from viper.authoring import input, plan, stage
from viper.outputs import output
from viper.roles import DataRole

from bami.data.k562_phase_heatmap import build_phase_heatmap

parser = ArgumentParser()
parser.add_argument("comparison_run")
args = parser.parse_args()

plot = stage(
    build_phase_heatmap,
    stage_id="build_k562_phase_heatmap",
    inputs=(
        input(
            "phase_enrichment",
            source=artifact(args.comparison_run, "phase_enrichment"),
        ),
    ),
    outputs={
        "phase_heatmap": output(
            relative_path="phase_enrichment_heatmap.png",
            data_role=DataRole.BENCHMARK,
        ),
    },
)

result = execution.run(plan(stage=plot, output="phase_heatmap", framework="numpy"))
print(result.path)

