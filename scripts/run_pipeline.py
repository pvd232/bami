"""Run BAMI preparation and control diagnostics on a CUDA worker.

Run from the repository root::

    uv run --locked python scripts/run_pipeline.py
"""

import os

import torch
from viper import execution
from viper.authoring import experiment, plan, replicate, variant
from viper.runtime import CUDAComputeSpec
from viper.storage import load_storage_settings, publication_status

from bami import pipeline

preparation = (
    pipeline.K562_DOWNLOAD,
    pipeline.GEARS_K562_DOWNLOAD,
    pipeline.qc,
    pipeline.normalization,
    pipeline.control_panel,
    pipeline.response_panel,
    pipeline.expression,
    pipeline.nuisance,
    pipeline.control_programs,
)


diagnostics = (pipeline.program_diagnostics,)


study = experiment(
    experiment_id="bami_preparation",
    variants=(
        variant(
            "baseline",
            stages=(*preparation, *diagnostics),
            estimator=pipeline.control_programs.outputs["control_programs"],
        ),
    ),
    replicates=(replicate(seed=9),),
)

if __name__ == "__main__":
    # 1. Show progress in redirected job logs unless the caller opts out.
    os.environ.setdefault("VIPER_PROGRESS", "1")

    # 2. Read the workspace settings and require cloud publication.
    storage = load_storage_settings()

    if storage.destination.kind != "viper_cloud":
        raise RuntimeError("BAMI requires cloud publication")

    # 3. Plan the experiment on the available GPU.
    run_plan = plan(
        experiment=study,
        compute=CUDAComputeSpec(
            model=torch.cuda.get_device_name(0),
            count=1,
        ),
        reproducibility="reproducible",
    )

    # 4. Run the ten stages and capture the resolved run path.
    result = execution.run(plan=run_plan)

    # 5. Wait for VIPER to verify every cloud copy before printing the path.
    if result.publication_path is None:
        raise RuntimeError("Missing publication record")

    publication = publication_status(result.publication_path, wait=True)

    if publication.status != "complete":
        raise RuntimeError(f"Publication failed: {publication.error}")

    print(result.path)
