"""Run the 2 × 2 control preprocessing ablation on CUDA.

From the repository root:

    uv run --locked python scripts/preprocessing_factorial.py

All four arms consume the archived control expression and nuisance
measurements from BAMI preparation run 01M9T4BSFRVMK5YZMV0935DDT6.
"""

import json
from hashlib import file_digest
from pathlib import Path

import torch
from viper import execution
from viper.authoring import (
    StageDraft,
    experiment,
    input,
    plan,
    replicate,
    stage,
    variant,
)
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import CUDAComputeSpec
from viper.storage import publication_status

from bami.diagnostics.control_preprocessing import (
    complete_cluster_count,
    mean_cluster_coverage,
    positive_separation_rate,
    preprocessing_cosine_summary,
    retained_cluster_count,
)

PREPARATION_RUN = "01M9T4BSFRVMK5YZMV0935DDT6"

from bami.diagnostics.control_preprocessing_factorial import (
    CONDITIONS,
    FactorialFitConfig,
    InterceptTreatment,
    NonnegativeTransform,
    compare_factorial_preprocessing,
    condition_name,
    fit_factorial_arm,
    separation_contrast,
)


def main() -> None:
    # 1. Bind the exact original preparation payloads under the current schema.
    # The historical preparation record uses the superseded local reference
    # schema. Preserve the original payload identities before admitting them
    # as declared external inputs to this run.
    expression_path = "inputs/control_expression.npz"
    nuisance_path = "inputs/control_nuisance_variables.npz"
    for path, expected in (
        (
            expression_path,
            "fedcb553c21fef4fd3e14f48425fd16eadaad353c6437b24d625fb1249d4926a",
        ),
        (
            nuisance_path,
            "dc525d1a378147b310ca1b109be0cf11584540cbd9312cd95868a3c7796884b4",
        ),
    ):
        with Path(path).open("rb") as stream:
            digest = file_digest(stream, "sha256").hexdigest()
        if digest != expected:
            raise ValueError(
                f"Preparation payload differs from {PREPARATION_RUN}: {path}"
            )

    expression = input(
        "control_expression",
        path=expression_path,
        data_role=DataRole.TRAIN,
    )

    nuisance = input(
        "control_nuisance_variables",
        path=nuisance_path,
        data_role=DataRole.TRAIN,
    )

    # 2. Declare the four paired fits.
    def fit_arm(
        intercept: InterceptTreatment,
        nonnegative: NonnegativeTransform,
    ) -> StageDraft:
        condition = condition_name(intercept, nonnegative)
        return stage(
            fit_factorial_arm,
            stage_id=f"fit_{condition}",
            config=FactorialFitConfig(
                intercept=intercept,
                nonnegative=nonnegative,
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

    fits = {
        condition_name(intercept, transform): fit_arm(intercept, transform)
        for intercept, transform in CONDITIONS
    }

    # 3. Attach the diagnostic and its declared metrics.
    comparison = stage(
        compare_factorial_preprocessing,
        stage_id="compare_factorial_preprocessing",
        inputs={name: fit.outputs["candidates"] for name, fit in fits.items()},
        outputs={
            "stability": output(
                relative_path="stability.json",
                data_role=DataRole.TRAIN,
            )
        },
        computations=(
            preprocessing_cosine_summary,
            positive_separation_rate,
            retained_cluster_count,
            complete_cluster_count,
            mean_cluster_coverage,
            separation_contrast,
        ),
        file_access="declared",
        reuse="never",
    )

    # 4. Declare a single paired experiment with a common seed.
    study = experiment(
        experiment_id="control_preprocessing_factorial",
        variants=(
            variant(
                "paired",
                stages=(*fits.values(), comparison),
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
    report = json.loads(run.output.read_bytes())

    for arm, result in report["arms"].items():
        print(f"\n{arm}")

        separation = result["mean_separation"]
        if separation is not None:
            print(f"  Mean separation:   {separation:.6f}")
            print(f"  Mean consistency:  {result['mean_consistency']:.6f}")
            print(f"  Positive rate:     {result['positive_separation_rate']:.2%}")
        else:
            print("  Mean separation:   undefined")

        print(f"  Comparisons:       {result['eligible_comparisons']:,}")
        print(f"  Retained clusters: {result['retained_clusters']}/30")
        print(f"  Complete clusters: {result['complete_clusters']}/30")
        print(f"  Mean coverage:     {result['mean_cluster_coverage']:.2%}")

    print("\nFactorial contrasts (mean cosine separation):")
    for name, effect in report["effects"].items():
        value = None if effect is None else effect["value"]
        print(f"  {name}: {value}")
    print(f"Run ID:                 {run.run_id}")


if __name__ == "__main__":
    main()
