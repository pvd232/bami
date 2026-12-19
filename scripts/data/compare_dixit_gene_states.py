"""Download the reference counts, reconstruct states, then compare fixed programs."""

from argparse import ArgumentParser

from viper import artifact, execution
from viper.authoring import experiment, plan, replicate, stage, variant
from viper.outputs import output
from viper.roles import DataRole

from bami.data.dixit_gene_states import (
    DIXIT_WT_DOWNLOAD,
    compare_dixit_gene_states,
    reconstruct_dixit_states,
)

parser = ArgumentParser()
parser.add_argument("--download-only", action="store_true")
parser.add_argument("--download-run")
parser.add_argument("--reconstruct-only", action="store_true")
parser.add_argument("--reference-run")
parser.add_argument("--consensus-run", default="01MA77GT6JBW0Z1DBYG8EPY1GG")
args = parser.parse_args()


def benchmark(path):
    return output(relative_path=path, data_role=DataRole.BENCHMARK)


if args.download_only:
    result = execution.run(
        plan(stage=DIXIT_WT_DOWNLOAD, output="wild_type_counts", framework="numpy")
    )
else:
    counts = (
        artifact(args.download_run, "wild_type_counts")
        if args.download_run
        else DIXIT_WT_DOWNLOAD.outputs["wild_type_counts"]
    )
    reconstruction = stage(
        reconstruct_dixit_states,
        stage_id="reconstruct_dixit_gene_states",
        inputs={"wild_type_counts": counts},
        outputs={
            "state_signatures": benchmark("state_signatures.npz"),
            "state_assignments": benchmark("state_assignments.csv"),
            "reconstruction_audit": benchmark("reconstruction_audit.json"),
        },
    )
    if args.reconstruct_only:
        stages = (
            (reconstruction,)
            if args.download_run
            else (DIXIT_WT_DOWNLOAD, reconstruction)
        )
        estimator = reconstruction.outputs["state_signatures"]
    else:
        fit = artifact(
            args.consensus_run, "consensus_programs", stage="recover_clipped_consensus"
        )
        signatures = (
            artifact(args.reference_run, "state_signatures")
            if args.reference_run
            else reconstruction.outputs["state_signatures"]
        )
        comparison = stage(
            compare_dixit_gene_states,
            stage_id="compare_dixit_gene_states",
            inputs={"fit": fit, "state_signatures": signatures},
            outputs={
                "gene_similarity": benchmark("gene_similarity.csv"),
                "shared_genes": benchmark("shared_genes.csv"),
                "gene_heatmap": benchmark("gene_heatmap.png"),
            },
        )
        stages = (
            (comparison,)
            if args.reference_run
            else (
                (reconstruction, comparison)
                if args.download_run
                else (DIXIT_WT_DOWNLOAD, reconstruction, comparison)
            )
        )
        estimator = comparison.outputs["gene_similarity"]
    study = experiment(
        experiment_id=(
            "dixit_gene_level_validation"
            if args.reconstruct_only
            else "dixit_gene_level_comparison_"
            + (args.reference_run.lower() if args.reference_run else "combined")
        ),
        variants=(
            variant(
                "reference_" + args.reference_run.lower()
                if args.reference_run
                else "reconstructed_wt",
                stages=stages,
                estimator=estimator,
            ),
        ),
        replicates=(replicate(seed=9),),
    )
    result = execution.run(plan(experiment=study, framework="numpy"))
print(result.path)
print("RUN_ID:", result.run_id)
