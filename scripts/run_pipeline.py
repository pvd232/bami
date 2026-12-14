"""Compose the BAMI preparation experiment and its diagnostics."""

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
    # 1. Require cloud publication before starting computation.
    storage = load_storage_settings()

    if storage.destination.kind != "viper_cloud":
        raise RuntimeError("BAMI requires cloud publication")

    # 2. Plan the experiment on the available GPU.
    run_plan = plan(
        experiment=study,
        compute=CUDAComputeSpec(
            model=torch.cuda.get_device_name(0),
            count=1,
        ),
        reproducibility="reproducible",
    )

    # 3. Execute the pipeline.
    result = execution.run(plan=run_plan)

    # 4. Require successful artifact publication.
    if result.publication_path is None:
        raise RuntimeError("Missing publication record")

    publication = publication_status(result.publication_path, wait=True)

    if publication.status != "complete":
        raise RuntimeError(f"Publication failed: {publication.error}")

    print(result.path)
