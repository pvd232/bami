"""Publish the shared K562 inputs, then fit each control bank on CUDA.

Run from the BAMI repository root with the pinned VIPER checkout::

    uv run --locked python scripts/run_pipeline.py

The source import is pinned in bami.data.annotation_stages. Provision the
candidateDensity and exactKMeans Lean executables before fitting.
"""

import os

import torch
from viper import execution
from viper.authoring import RunPlanDraft, plan
from viper.runtime import CUDAComputeSpec
from viper.storage import load_storage_settings, publication_status

from bami.pipeline import control_programs, preparation


def publish(run_plan: RunPlanDraft) -> str:
    """Execute one VIPER plan and return its resolved path after cloud publication."""
    result = execution.run(plan=run_plan)
    if result.status != "succeeded" or result.publication_path is None:
        raise RuntimeError(f"Unpublished run {result.path}")
    status = publication_status(result.publication_path, wait=True)
    if status.status != "complete":
        raise RuntimeError(f"Publication failed for {result.path}: {status.error}")
    print(result.run_id, result.path, flush=True)
    return str(result.path)


def main() -> None:
    """Publish shared resources once and run each control variant separately."""
    os.environ.setdefault("VIPER_PROGRESS", "1")
    if load_storage_settings().destination != "viper_cloud":
        raise RuntimeError("BAMI requires cloud publication")
    gpu = CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1)

    # 1. Save the catalog, annotations, TxPert assignments and control partitions.
    shared = publish(plan(experiment=preparation(), framework="numpy"))

    # 2. Each bank uses the same training artifact. Stop at the consensus output.
    study = control_programs(shared)
    for name in study.variants:
        print(f"Fitting {name}", flush=True)
        run_plan = plan(
            experiment=study,
            variant=name,
            framework="torch",
            compute=gpu,
            reproducibility="reproducible",
        )
        publish(run_plan)


if __name__ == "__main__":
    main()
