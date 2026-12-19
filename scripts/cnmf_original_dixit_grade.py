"""Grade the provisioned original 19-program bank without repeating a fit.

Run from the repository root after recovering the same SHA-256-pinned
Dixit inputs used by cnmf_historical_dixit_grade:

    VIPER_PROGRESS=1 uv run --locked python -u scripts/cnmf_original_dixit_grade.py
"""

from viper import execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.config import DiagnosticConfig
from viper.outputs import output
from viper.roles import DataRole

from bami.diagnostics.cnmf_dixit_grade import REFERENCES
from bami.diagnostics.cnmf_filter_scores import cosine_endpoint_mean
from bami.diagnostics.cnmf_original_dixit_grade import grade_original_control_bank


def main() -> None:
    """Bind the original provisioned artifact and both external references."""
    # 1. Bind the immutable original bank and two independently reconstructed
    # reference resolutions. Each input has a distinct path and scientific role.
    inputs = [
        input(
            "original_control_programs",
            path="inputs/control_programs.npz",
            data_role=DataRole.TRAIN,
        )
    ]
    for label in REFERENCES:
        inputs.append(
            input(
                label,
                path=f"inputs/cnmf_historical_dixit/{label}.npz",
                data_role=DataRole.BENCHMARK,
            )
        )

    # 2. Register the diagnostic and reuse the certified endpoint mean.
    comparison = stage(
        grade_original_control_bank,
        stage_id="grade_original_control_bank",
        config=DiagnosticConfig(),
        inputs=tuple(inputs),
        outputs={
            "grade": output(relative_path="grade.json", data_role=DataRole.BENCHMARK)
        },
        computations=(cosine_endpoint_mean,),
        reuse="never",
    )
    study = experiment(
        experiment_id="cnmf_original_dixit_grade",
        variants=(
            variant(
                "original_retained_programs",
                stages=(comparison,),
                estimator=comparison.outputs["grade"],
            ),
        ),
        replicates=(replicate(seed=9),),
    )

    # 3. Execute the small exact integer rank-product calculation on CPU.
    print("Grading the original 19 stored control programs.", flush=True)
    run = execution.run(plan(experiment=study, framework="numpy"))
    if run.status != "succeeded":
        raise RuntimeError(f"Original bank grading failed: {run.path}")
    print(f"Verified run: {run.run_id}", flush=True)
    print(f"Run manifest: {run.path}", flush=True)


if __name__ == "__main__":
    main()
