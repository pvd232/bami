"""Grade recovered historical cNMF banks against both Dixit references.

Run from the repository root after recovering the SHA-256-pinned archives:

    VIPER_PROGRESS=1 uv run --locked python -u scripts/cnmf_historical_dixit_grade.py

Each archive is under inputs/cnmf_historical_dixit and is authenticated
again by the diagnostic before decoding its arrays.
"""

from pathlib import Path

import torch
from viper import execution
from viper.authoring import (
    experiment,
    input,
    plan,
    replicate,
    stage,
    variant,
)
from viper.config import DiagnosticConfig
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import CUDAComputeSpec

from bami.diagnostics.cnmf_dixit_grade import REFERENCES
from bami.diagnostics.cnmf_filter_scores import cosine_endpoint_mean
from bami.diagnostics.cnmf_historical_dixit_grade import (
    INPUT_DIGESTS,
    grade_historical_banks,
)


def main() -> None:
    """Bind each recovered archive once and execute the certified comparison."""
    # 1. Bind content-addressed historical files at distinct local paths.
    # The journal records the original producing run, stage, and SHA-256.
    directory = Path("inputs/cnmf_historical_dixit")
    inputs = []
    for name in INPUT_DIGESTS:
        path = directory / f"{name}.npz"
        if not path.is_file():
            raise FileNotFoundError(path)
        role = DataRole.BENCHMARK if name in REFERENCES else DataRole.TRAIN
        inputs.append(input(name, path=path.as_posix(), data_role=role))

    # 2. Register the diagnostic and the existing Lean-backed mean metric.
    comparison = stage(
        grade_historical_banks,
        stage_id="grade_historical_banks",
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

    # 3. Freeze one experiment using CUDA only for reconstructed centroids.
    study = experiment(
        experiment_id="cnmf_historical_dixit_grade",
        variants=(
            variant(
                "archived_density_and_factorial_banks",
                stages=(comparison,),
                estimator=comparison.outputs["grade"],
            ),
        ),
        replicates=(replicate(seed=9),),
    )
    print(
        f"Grading eight archived banks against both reference resolutions "
        f"on {torch.cuda.get_device_name(0)}.",
        flush=True,
    )
    run = execution.run(
        plan(
            experiment=study,
            framework="torch",
            compute=CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1),
        )
    )
    if run.status != "succeeded":
        raise RuntimeError(f"Dixit grading failed: {run.path}")
    print(f"Verified run: {run.run_id}", flush=True)
    print(f"Run manifest: {run.path}", flush=True)


if __name__ == "__main__":
    main()
