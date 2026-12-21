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
from viper.execution.results import RunExecutionResult
from viper.runtime import CUDAComputeSpec
from viper.storage import load_storage_settings, publication_status, workflow

from bami.pipeline import control_programs, preparation


def execute(run_plan: RunPlanDraft) -> RunExecutionResult:
    """Return the verified local run while VIPER publishes its immutable files."""
    result = execution.run(plan=run_plan)
    if result.status != "succeeded" or result.publication_path is None:
        raise RuntimeError(f"Missing verified run or publication for {result.path}")
    print("Verified", result.run_id, result.path, flush=True)
    return result


def main() -> None:
    """Publish four independently verified runs under a single VIPER workflow."""
    os.environ.setdefault("VIPER_PROGRESS", "1")
    if getattr(load_storage_settings().destination, "kind", None) != "viper_cloud":
        raise RuntimeError("BAMI requires cloud publication")
    gpu = CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1)

    # Keep a single inventory of verified files and producer runs. Each fit
    # consumes the same training reference and keeps its own seed and run ID.
    with workflow() as publication:
        shared = execute(plan(experiment=preparation(), framework="numpy"))
        runs = [shared]
        study = control_programs(shared.reference)
        for name in study.variants:
            print(f"Fitting {name}", flush=True)
            fit = plan(
                experiment=study,
                variant=name,
                framework="torch",
                compute=gpu,
                reproducibility="reproducible",
            )
            runs.append(execute(fit))

        if any(r.publication_path != publication.operation_path for r in runs):
            raise RuntimeError("Run escaped the shared publication workflow")

    # Exiting workflow seals its inventory. Only then can cloud publication finish.
    status = publication_status(publication.operation_path, wait=True)
    if status.status != "complete":
        raise RuntimeError(f"Publication failed: {status.error}")
    for result in runs:
        print("Published", result.run_id, result.path, flush=True)


if __name__ == "__main__":
    main()
