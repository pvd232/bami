"""Run split-half consensus recovery on the pinned control fit.

Restore inputs/control_programs.npz from fit_control_programs in
01M9T4BSFRVMK5YZMV0935DDT6. From the repository root run
    python -m scripts.control_recovery
"""

import torch
from viper import execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import CUDAComputeSpec
from viper.storage import publication_status

from bami.diagnostics.population_rate import population_rate
from bami.diagnostics.recovery_stage import measure_recovery, recovery_summary


def main() -> None:
    """Bind the archived candidate tensor to a single exhaustive diagnostic."""
    # 1. Declare the original fit as the only experimental input.
    diagnostic = stage(
        measure_recovery,
        stage_id="measure_recovery",
        inputs=(
            input("fit", path="inputs/control_programs.npz", data_role=DataRole.TRAIN),
        ),
        outputs={
            "recovery": output(relative_path="recovery.json", data_role=DataRole.TRAIN)
        },
        computations=(recovery_summary, population_rate),
        file_access="declared",
        reuse="never",
    )
    # 2. One replicate enumerates the complete partition space.
    study = experiment(
        experiment_id="control_recovery",
        variants=(
            variant(
                "six_vs_six",
                stages=(diagnostic,),
                estimator=diagnostic.outputs["recovery"],
            ),
        ),
        replicates=(replicate(seed=0),),
    )
    run = execution.run(
        plan(
            experiment=study,
            framework="torch",
            compute=CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1),
            reproducibility="reproducible",
        )
    )
    print("Run", run.run_id, flush=True)
    # 3. Wait for the artifact and both measurement records to be published.
    if run.publication_path is None:
        raise RuntimeError("Missing publication record")
    publication = publication_status(run.publication_path, wait=True)
    if publication.status != "complete":
        raise RuntimeError(publication.error)
    print("Publication", publication.status)


if __name__ == "__main__":
    main()
