"""Compare the frozen clipping arm to the independent Pulver reference."""

from argparse import ArgumentParser

from viper import artifact, execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.outputs import output
from viper.roles import DataRole

from bami.data.k562_factorial_consensus import recover_clipped_consensus
from bami.data.k562_phase_enrichment import compare_k562_phases
from bami.data.k562_phase_heatmap import build_phase_heatmap

SOURCE_RUN = "01MA6FWJRNNB73PBVV64BGYM6B"

parser = ArgumentParser()
parser.add_argument(
    "--candidate-file",
    help="Digest-verified external fallback when historical lineage verification fails",
)
args = parser.parse_args()

# Preserve the original artifact binding whenever its historical verifier admits it.
# The recovery stage independently checks the recorded SHA-256 in either case.
if args.candidate_file:
    candidate = input("candidates", path=args.candidate_file, data_role=DataRole.TRAIN)
else:
    candidate = input(
        "candidates",
        source=artifact(SOURCE_RUN, "candidates", stage="fit_remove_intercept_clip"),
    )

consensus = stage(
    recover_clipped_consensus,
    stage_id="recover_clipped_consensus",
    inputs=(candidate,),
    outputs={
        "consensus_programs": output(
            relative_path="consensus_programs.npz",
            data_role=DataRole.TRAIN,
        ),
    },
)

comparison = stage(
    compare_k562_phases,
    stage_id="compare_clipped_k562_phases",
    inputs=(
        input("fit", source=consensus.outputs["consensus_programs"]),
        input(
            "pulver",
            source=artifact("01MA72YCZN6V2CNRS3D94BF8WD", "pulver_rhythmicity"),
        ),
    ),
    outputs={
        "phase_enrichment": output(
            relative_path="phase_enrichment.csv",
            data_role=DataRole.BENCHMARK,
        ),
    },
)

heatmap = stage(
    build_phase_heatmap,
    stage_id="plot_clipped_k562_phases",
    inputs=(input("phase_enrichment", source=comparison.outputs["phase_enrichment"]),),
    outputs={
        "phase_heatmap": output(
            relative_path="phase_enrichment_clipped_heatmap.png",
            data_role=DataRole.BENCHMARK,
        ),
    },
)

study = experiment(
    experiment_id="clipped_k562_phase_enrichment",
    variants=(
        variant(
            "remove_intercept_clip",
            stages=(consensus, comparison, heatmap),
            estimator=comparison.outputs["phase_enrichment"],
        ),
    ),
    replicates=(replicate(seed=9),),
)
result = execution.run(plan(experiment=study, framework="numpy"))
print(result.path)
