"""Reuse exact downloaded reference, baseline assignments, and 25 BAMI programs."""

from argparse import ArgumentParser

from viper import artifact, execution
from viper.authoring import plan, stage
from viper.outputs import output
from viper.roles import DataRole

from bami.data.dixit_reduction_ablation import ablate_dixit_cnmf, ablate_dixit_pca

parser = ArgumentParser()
parser.add_argument("representation", choices=("pca", "cnmf"))
args = parser.parse_args()

inputs = {
    "wild_type_counts": artifact("01MA7ABV14AD01BTJ1HYCMBZ3Z", "wild_type_counts"),
    "fit": artifact(
        "01MA77GT6JBW0Z1DBYG8EPY1GG",
        "consensus_programs",
        stage="recover_clipped_consensus",
    ),
    "state_reference": artifact("01MA7AFZMWRN2XCRRJFTGAY93B", "state_signatures"),
}

outputs = {
    name: output(relative_path=path, data_role=DataRole.BENCHMARK)
    for name, path in {
        "ablation_summary": "ablation_summary.csv",
        "ablation_similarity": "ablation_similarity.csv",
        "ablation_states": "ablation_states.npz",
        "ablation_audit": "ablation_audit.json",
        "ablation_heatmap": "ablation_heatmap.png",
    }.items()
}

comparison = stage(
    ablate_dixit_pca if args.representation == "pca" else ablate_dixit_cnmf,
    stage_id=f"ablate_dixit_{args.representation}",
    inputs=inputs,
    outputs=outputs,
)
result = execution.run(
    plan(stage=comparison, output="ablation_summary", framework="numpy")
)
print(result.path)
print("RUN_ID:", result.run_id)
