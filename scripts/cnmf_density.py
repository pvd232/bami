"""Run CNMF-01 density calibration on the frozen candidate bank."""

import json
from argparse import ArgumentParser
from fractions import Fraction

import torch

from viper import artifact, execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import CUDAComputeSpec
from viper.storage import publication_status

from bami.diagnostics.cnmf_density import (
    SOURCE_RUN,
    SOURCE_STAGE,
    calibrate_density,
    mean_density_endpoint,
    zero_density_share,
)


def main() -> None:
    """Declare, execute, publish and display the density calibration."""
    parser = ArgumentParser()
    parser.add_argument(
        "--candidate-file",
        help="Digest-verified fallback for the historical artifact",
    )
    args = parser.parse_args()

    print(f"Binding candidate bank {SOURCE_RUN}/{SOURCE_STAGE}.", flush=True)
    candidate = (
        input(
            "candidates",
            path=args.candidate_file,
            data_role=DataRole.TRAIN,
        )
        if args.candidate_file
        else input(
            "candidates",
            source=artifact(
                SOURCE_RUN,
                "candidates",
                stage=SOURCE_STAGE,
            ),
        )
    )

    calibration = stage(
        calibrate_density,
        stage_id="calibrate_density",
        inputs=(candidate,),
        outputs={
            "density_calibration": output(
                relative_path="density_calibration.json",
                data_role=DataRole.TRAIN,
            ),
        },
        computations=(
            mean_density_endpoint,
            zero_density_share,
        ),
        # The independent Lean executable requires the supported child-process
        # access mode. Candidate bytes remain declared and digest-checked.
        file_access="unrestricted",
        reuse="never",
    )
    study = experiment(
        experiment_id="cnmf_density_calibration_v2",
        variants=(
            variant(
                "remove_intercept_clip",
                stages=(calibration,),
                estimator=calibration.outputs["density_calibration"],
            ),
        ),
        replicates=(replicate(seed=9),),
    )

    print(f"Executing density calibration on {torch.cuda.get_device_name(0)}.", flush=True)
    run = execution.run(
        plan(
            experiment=study,
            framework="torch",
            compute=CUDAComputeSpec(
                model=torch.cuda.get_device_name(0),
                count=1,
            ),
            reproducibility="reproducible",
        )
    )

    print(f"Run ID: {run.run_id}; waiting for publication.", flush=True)
    if run.publication_path is None:
        raise RuntimeError("Missing publication record")
    publication = publication_status(run.publication_path, wait=True)
    if publication.status != "complete":
        raise RuntimeError(publication.error)

    report = json.loads(run.output.read_bytes())
    print(f"Candidates: {report['candidate_count']}", flush=True)
    for percentile, bounds in report["quantiles"].items():
        lo = float(Fraction(bounds["lower"]))
        hi = float(Fraction(bounds["upper"]))
        print(f"P{percentile}: [{lo:.8f}, {hi:.8f}]", flush=True)
    print("Density calibration published.", flush=True)


if __name__ == "__main__":
    main()
