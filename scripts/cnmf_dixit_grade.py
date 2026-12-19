"""Grade frozen cNMF consensus programs against the Dixit references.

Run from the repository root:

    VIPER_PROGRESS=1 uv run --locked python -u scripts/cnmf_dixit_grade.py

The diagnostic binds the archived density-screen consensus banks and the
two immutable reconstructed K562 reference signatures.
"""

from viper import artifact, execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.config import DiagnosticConfig
from viper.outputs import output
from viper.roles import DataRole

from bami.diagnostics.cnmf_dixit_grade import (
    FIT_URI,
    REFERENCES,
    grade_dixit_banks,
)
from bami.diagnostics.cnmf_filter_scores import (
    FIT_DIGESTS,
    cosine_endpoint_mean,
)


def main() -> None:
    """Evaluate the archived consensus banks against both reference resolutions."""

    # 1. Bind the four existing consensus banks.
    inputs = []
    for condition in FIT_DIGESTS:
        inputs.append(
            input(
                condition,
                source=artifact(
                    run=FIT_URI,
                    stage=f"fit_{condition}_consensus",
                    name="clustering",
                ),
                path=f"inputs/{condition}/clustering.npz",
            )
        )

    # 2. Bind the independent 11-state and 17-state reference signatures.
    for label, reference in REFERENCES.items():
        inputs.append(
            input(
                label,
                source=artifact(
                    reference["uri"],
                    "state_signatures",
                    stage="reconstruct_dixit_gene_states",
                ),
                path=f"inputs/{label}/state_signatures.npz",
            )
        )

    # 3. Declare the certified diagnostic.
    comparison = stage(
        grade_dixit_banks,
        stage_id="grade_dixit_banks",
        config=DiagnosticConfig(),
        inputs=tuple(inputs),
        outputs={
            "grade": output(
                relative_path="grade.json",
                data_role=DataRole.BENCHMARK,
            ),
        },
        computations=(cosine_endpoint_mean,),
        reuse="never",
    )

    # 4. Declare the experiment.
    study = experiment(
        experiment_id="cnmf_dixit_grade",
        variants=(
            variant(
                "frozen_density_screen",
                stages=(comparison,),
                estimator=comparison.outputs["grade"],
            ),
        ),
        replicates=(replicate(seed=9),),
    )

    # 5. Execute and return after local verification.
    print("Grading consensus banks against Dixit references.", flush=True)

    run = execution.run(
        plan(
            experiment=study,
            framework="numpy",
        )
    )

    if run.status != "succeeded":
        raise RuntimeError(f"Dixit grading failed: {run.path}")

    print(f"Verified run: {run.run_id}", flush=True)
    print(f"Run manifest: {run.path}", flush=True)


if __name__ == "__main__":
    main()
