"""Run the paired true-cosine reanalysis from the saved fit and panel.

From the BAMI root, restore the pinned inputs used by restart_report.py, then run
    uv run --locked python scripts/control_similarity.py
Pass the resulting run ID to scripts/verify_restart_similarity.py.
"""

from viper import execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.outputs import output
from viper.roles import DataRole

from bami.diagnostics.population_rate import population_rate
from bami.diagnostics.restart_similarity import measure_similarity, restart_summary


def run_analysis() -> str:
    """Keep candidate weights, assignments and the comparison inventory fixed."""
    # 1. Bind the saved fit and the original 51 pairs as declared inputs.
    diagnostic = stage(
        measure_similarity,
        stage_id="measure_similarity",
        inputs=(
            input("fit", path="inputs/control_programs.npz", data_role=DataRole.TRAIN),
            input("pairs", path="inputs/program-pairs.csv", data_role=DataRole.TRAIN),
        ),
        outputs={
            "similarity": output(
                relative_path="similarity.json", data_role=DataRole.TRAIN
            )
        },
        computations=(restart_summary, population_rate),
        file_access="declared",
        reuse="never",
    )
    # 2. Replay the fixed fit once. Its 12 restarts are the experimental units.
    study = experiment(
        experiment_id="control_similarity",
        variants=(
            variant(
                "true_cosine",
                stages=(diagnostic,),
                estimator=diagnostic.outputs["similarity"],
            ),
        ),
        replicates=(replicate(seed=0),),
    )
    # 3. Return the saved run identity for the independent Lean comparison.
    return execution.run(plan(experiment=study, framework="numpy")).run_id


if __name__ == "__main__":
    print(run_analysis(), flush=True)
