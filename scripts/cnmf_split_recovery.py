"""Time-box CNMF-01 independent recovery with a durable run for each split."""
from argparse import ArgumentParser
import json

import torch
from viper import execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import CUDAComputeSpec
from viper.storage import publication_status

from bami.diagnostics.cnmf_filter_scores import cosine_endpoint_mean
from bami.diagnostics.cnmf_split_recovery import SplitConfig, fit_split, measure_split


def main() -> None:
    """Run one predeclared split, preserving its exact fits before scoring."""
    parser = ArgumentParser()
    parser.add_argument("--split",type=int,default=0,help="Zero-based index in the frozen 32-split screen")
    args = parser.parse_args()
    fit = stage(fit_split,stage_id="fit_split",
        config=SplitConfig(screen_index=args.split),
        inputs=(input("candidates",path="inputs/factorial_remove_clip_candidates.npz",data_role=DataRole.TRAIN),),
        outputs={"fits":output(relative_path="fits.npz",data_role=DataRole.TRAIN)},
        file_access="unrestricted",reuse="never")
    recovery = stage(measure_split,stage_id="measure_split",
        inputs=(input("fits",source=fit.outputs["fits"]),),
        outputs={"recovery":output(relative_path="recovery.json",data_role=DataRole.TRAIN)},
        computations=(cosine_endpoint_mean,),reuse="never")
    study = experiment(experiment_id="cnmf_split_recovery_screen",variants=(variant(f"split_{args.split:02d}",
        stages=(fit,recovery),estimator=recovery.outputs["recovery"]),),replicates=(replicate(seed=9),))
    print(f"Starting independent split {args.split+1}/32.",flush=True)
    run = execution.run(plan(experiment=study,framework="torch",
        compute=CUDAComputeSpec(model=torch.cuda.get_device_name(0),count=1),reproducibility="reproducible"))
    print(f"Run {run.run_id}; publishing.",flush=True)
    if run.publication_path is None:
        raise RuntimeError("Missing publication")
    p = publication_status(run.publication_path,wait=True)
    if p.status != "complete":
        raise RuntimeError(p.error)
    report = json.loads(run.output.read_bytes())
    for condition,arms in report["arms"].items():
        for policy,row in arms.items():
            print(condition,policy,"recovery",row["recovery"]["value"],"matched",row["matched"]["value"],
                  "unmatched",row["unmatched"],flush=True)
    print("Fit elapsed seconds",report["fit_elapsed_seconds"],flush=True)


if __name__ == "__main__":
    main()
