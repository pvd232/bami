"""Build matched GO memberships and compare 25 programs to nine states."""

from argparse import ArgumentParser

from viper import artifact, execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.outputs import output
from viper.roles import DataRole

from bami.data.dixit_go_membership import build_dixit_go_membership
from bami.data.dixit_state_comparison import compare_dixit_states

parser = ArgumentParser()
parser.add_argument("go_run")
parser.add_argument("consensus_run")
args = parser.parse_args()

fit = artifact(
    args.consensus_run, "consensus_programs", stage="recover_clipped_consensus"
)
inputs = {
    "fit": fit,
    "dixit": artifact("01MA72YCZN6V2CNRS3D94BF8WD", "dixit_enrichment"),
    "go_ontology": artifact(args.go_run, "go_ontology"),
}
for i in range(27):
    name = f"go_annotations_{i:02d}"
    inputs[name] = artifact(args.go_run, name)

mapping = stage(
    build_dixit_go_membership,
    stage_id="build_dixit_go_membership",
    inputs=inputs,
    outputs={
        "term_mapping": output(
            relative_path="term_mapping.csv", data_role=DataRole.BENCHMARK
        ),
        "go_membership": output(
            relative_path="go_membership.npz", data_role=DataRole.BENCHMARK
        ),
    },
)
comparison = stage(
    compare_dixit_states,
    stage_id="compare_dixit_states",
    inputs=(
        input("fit", source=fit),
        input("membership", source=mapping.outputs["go_membership"]),
    ),
    outputs={
        "program_go_effects": output(
            relative_path="program_go_effects.csv", data_role=DataRole.BENCHMARK
        ),
        "state_similarity": output(
            relative_path="state_similarity.csv", data_role=DataRole.BENCHMARK
        ),
        "dixit_heatmap": output(
            relative_path="dixit_state_heatmap.png", data_role=DataRole.BENCHMARK
        ),
    },
)
study = experiment(
    experiment_id="clipped_k562_dixit_comparison",
    variants=(
        variant(
            "remove_intercept_clip",
            stages=(mapping, comparison),
            estimator=comparison.outputs["state_similarity"],
        ),
    ),
    replicates=(replicate(seed=9),),
)
result = execution.run(plan(experiment=study, framework="numpy"))
print(result.path)
print("RUN_ID:", result.run_id)
