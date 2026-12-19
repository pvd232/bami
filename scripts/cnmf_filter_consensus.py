"""Execute the CNMF-01 reusable exact consensus clustering tranches."""

from argparse import ArgumentParser
import json
import torch

from viper import execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import CUDAComputeSpec
from viper.storage import publication_status

from bami.diagnostics.cnmf_density import (
    mean_density_endpoint, replay_density_calibration, zero_density_share,
)
from bami.diagnostics.cnmf_filter_consensus import (
    CONDITIONS,
    FilterConsensusConfig,
    candidate_retention,
    fit_filter_consensus,
    summarize_filter_memberships,
)
from bami.diagnostics.control_preprocessing import (
    mean_cluster_coverage,
    retained_cluster_count,
)


def main() -> None:
    """Bind the published calibration and declare reusable paired consensus fits."""
    parser = ArgumentParser()
    parser.add_argument(
        "--candidate-file",
        default="inputs/factorial_remove_clip_candidates.npz",
    )
    args = parser.parse_args()
    print("Binding frozen candidate bank, published calibration, and exact thresholds.", flush=True)
    candidate = input("candidates", path=args.candidate_file, data_role=DataRole.TRAIN)
    replay = stage(
        replay_density_calibration,
        stage_id="replay_density_calibration",
        inputs=(candidate,),
        outputs={"density_calibration": output(
            relative_path="density_calibration.json", data_role=DataRole.TRAIN,
        )},
        computations=(mean_density_endpoint, zero_density_share),
        file_access="unrestricted",
        reuse="never",
    )
    calibration = input("calibration", source=replay.outputs["density_calibration"])
    thresholds = input(
        "thresholds",
        path="experiments/cnmf_density_calibration_v2/thresholds.json",
        data_role=DataRole.TRAIN,
    )
    fits = {
        condition: stage(
            fit_filter_consensus,
            stage_id=f"fit_{condition}_consensus",
            config=FilterConsensusConfig(condition=condition),
            inputs=(candidate, calibration, thresholds),
            outputs={"clustering": output(
                relative_path="clustering.npz", data_role=DataRole.TRAIN,
            )},
            file_access="unrestricted",
            reuse="never",
        )
        for condition in CONDITIONS
    }
    summary = stage(
        summarize_filter_memberships,
        stage_id="summarize_filter_memberships",
        inputs={name: fit.outputs["clustering"] for name, fit in fits.items()},
        outputs={"membership_summary": output(
            relative_path="membership_summary.json", data_role=DataRole.TRAIN,
        )},
        computations=(candidate_retention, mean_cluster_coverage, retained_cluster_count),
        reuse="never",
    )
    study = experiment(
        experiment_id="cnmf_filter_consensus_v3",
        variants=(variant(
            "remove_intercept_clip",
            stages=(replay, *fits.values(), summary),
            estimator=summary.outputs["membership_summary"],
        ),),
        replicates=(replicate(seed=9),),
    )
    print("Starting four exact consensus fits; joint NMF fits reused.", flush=True)
    run = execution.run(plan(
        experiment=study,
        framework="torch",
        compute=CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1),
        reproducibility="reproducible",
    ))
    print(f"Run ID: {run.run_id}; waiting for publication.", flush=True)
    if run.publication_path is None:
        raise RuntimeError("Missing publication record")
    publication = publication_status(run.publication_path, wait=True)
    if publication.status != "complete":
        raise RuntimeError(publication.error)
    print(json.dumps(json.loads(run.output.read_bytes()), indent=2), flush=True)


if __name__ == "__main__":
    main()
