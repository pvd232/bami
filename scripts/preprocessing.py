"""Run the paired control preprocessing ablation on CUDA.

From the repository root:

    uv run --locked python scripts/control_preprocessing.py

Both arms consume the archived control expression and nuisance
measurements from BAMI preparation run 01M9T4BSFRVMK5YZMV0935DDT6.
"""

import json

import torch
from viper import artifact, execution
from viper.authoring import experiment, plan, replicate, stage, variant
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import CUDAComputeSpec
from viper.storage import publication_status

from bami.diagnostics.control_preprocessing import (
    PreprocessingFitConfig,
    fit_preprocessing_arm,
    compare_preprocessing,
    matched_restart_cosine,
    mean_matching_cosine,
    retained_cluster_count,
    complete_cluster_count,
    mean_cluster_coverage,
    stability_improvement,
)


PREPARATION_RUN = "01M9T4BSFRVMK5YZMV0935DDT6"


def main() -> None:
    # 1. Resolve the original preparation artifacts.
    expression = artifact(
        PREPARATION_RUN,
        "control_expression",
        stage="prepare_control_expression",
    )

    nuisance = artifact(
        PREPARATION_RUN,
        "control_nuisance_variables",
        stage="prepare_control_nuisance",
    )

    # 2. Declare the two paired fits.
    def fit_arm(method):
        return stage(
            fit_preprocessing_arm,
            stage_id=f"fit_{method}",
            config=PreprocessingFitConfig(
                preprocessing=method,
                n_restarts=12,
                n_programs=30,
            ),
            inputs={
                "control_expression": expression,
                "control_nuisance_variables": nuisance,
            },
            outputs={
                "candidates": output(
                    relative_path="candidates.npz",
                    data_role=DataRole.TRAIN,
                )
            },
            reuse="never",
        )

    shifted = fit_arm("minimum_shift")
    clipped = fit_arm("preserve_intercept_clip")

    # 3. Attach the diagnostic and its declared metrics.
    comparison = stage(
        compare_preprocessing,
        stage_id="compare_preprocessing",
        inputs={
            "minimum_shift": shifted.outputs["candidates"],
            "preserve_intercept_clip": clipped.outputs["candidates"],
        },
        outputs={
            "stability": output(
                relative_path="stability.json",
                data_role=DataRole.TRAIN,
            )
        },
        computations=(
            matched_restart_cosine,
            mean_matching_cosine,
            retained_cluster_count,
            complete_cluster_count,
            mean_cluster_coverage,
            stability_improvement,
        ),
        file_access="declared",
        reuse="never",
    )

    # 4. Declare a single paired experiment with a common seed.
    study = experiment(
        experiment_id="control_preprocessing",
        variants=(
            variant(
                "paired",
                stages=(shifted, clipped, comparison),
                estimator=comparison.outputs["stability"],
            ),
        ),
        replicates=(replicate(seed=9),),
    )

    # 5. Construct the execution plan.
    run_plan = plan(
        experiment=study,
        framework="torch",
        compute=CUDAComputeSpec(
            model=torch.cuda.get_device_name(0),
            count=1,
        ),
        reproducibility="reproducible",
    )

    # 6. Execute the paired experiment.
    run = execution.run(run_plan)

    if run.publication_path is None:
        raise RuntimeError("Missing publication record")

    publication = publication_status(
        run.publication_path,
        wait=True,
    )

    if publication.status != "complete":
        raise RuntimeError(publication.error)

    # 7. Retrieve the saved comparison.
    report = json.loads(
        artifact(
            run.run_id,
            "stability",
            stage="compare_preprocessing",
        ).read_bytes()
    )

    for arm in ("minimum_shift", "preserve_intercept_clip"):
        result = report[arm]

        print(f"\n{arm}")
        print(f"  Matching cosine:  {result['mean_matching_cosine']:.6f}")
        print(f"  Retained:         {result['retained_clusters']}/30")
        print(f"  Complete:         {result['complete_clusters']}/30")
        print(f"  Mean coverage:    {result['mean_cluster_coverage']:.2%}")

    print(f"\nStability improvement: {report['stability_improvement']:+.6f}")
    print(f"Run ID:                {run.run_id}")


if __name__ == "__main__":
    main()
