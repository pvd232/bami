"""Run shared recovery or fidelity from an authenticated CNMF-02 consensus."""

import json
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from urllib.request import Request, urlopen

import torch
from viper import execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.config import DiagnosticConfig
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import CUDAComputeSpec

from bami.data.cnmf_nuisance import DEVELOPMENT_SHA256, TRAIN_SHA256
from bami.diagnostics.cnmf_bank_sources import BANKS, INPUTS, hydrate, recover_file
from bami.diagnostics.cnmf_filter_scores import cosine_endpoint_mean
from bami.diagnostics.cnmf_secondary_scores import (
    mean_squared_error,
    score_fidelity,
    score_split_recovery,
)


def main() -> None:
    """Select one bank, one verified consensus archive, and a scoring tranche."""
    parser = ArgumentParser()
    parser.add_argument("--arm", choices=tuple(BANKS), required=True)
    parser.add_argument("--consensus-run", required=True)
    parser.add_argument("--consensus-sha256", required=True)
    parser.add_argument("--kind", choices=("fidelity", "recovery"), required=True)
    parser.add_argument("--receipts", type=Path, required=True)
    args = parser.parse_args()
    receipt = args.receipts / f"{args.arm}_{args.kind}.txt"
    if receipt.exists():
        print(receipt.read_text(), flush=True)
        return
    hydrate([args.arm])
    req = Request(
        "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token",
        headers={"Metadata-Flavor": "Google"},
    )
    with urlopen(req, timeout=10) as response:
        token: str = json.load(response)["access_token"]
    # Recover the exact consensus output referenced by the earlier verified run.
    name = f"consensus_{args.arm}_{args.consensus_run.lower()}"
    # Local verified output is usable before cloud publication.
    relative = (
        Path(".viper/workspaces")
        / args.consensus_run
        / "attempt-1/stages/fit_shared_consensus/consensus/consensus.npz"
    )
    local = Path.home() / "projects/bami" / relative
    destination = INPUTS / f"{name}.npz"
    if (
        local.is_file()
        and sha256(local.read_bytes()).hexdigest() == args.consensus_sha256
    ):
        copyfile(local, destination)
    else:
        recover_file(name, args.consensus_sha256, token)
    inputs = {
        "candidates": input(
            "candidates",
            path=(INPUTS / f"{args.arm}.npz").as_posix(),
            data_role=DataRole.TRAIN,
        ),
        "consensus": input(
            "consensus",
            path=(INPUTS / f"{name}.npz").as_posix(),
            data_role=DataRole.TRAIN,
        ),
    }
    if args.kind == "fidelity":
        recover_file("train", TRAIN_SHA256, token)
        recover_file("development", DEVELOPMENT_SHA256, token)
        inputs.update(
            {
                "train": input(
                    "train",
                    path=(INPUTS / "train.npz").as_posix(),
                    data_role=DataRole.TRAIN,
                ),
                "development": input(
                    "development",
                    path=(INPUTS / "development.npz").as_posix(),
                    data_role=DataRole.TUNE,
                ),
            }
        )
        diagnostic = stage(
            score_fidelity,
            stage_id="score_fidelity",
            config=DiagnosticConfig(),
            inputs=inputs,
            outputs={
                "fidelity": output(
                    relative_path="fidelity.json", data_role=DataRole.TUNE
                ),
                "predictions": output(
                    relative_path="predictions.npz", data_role=DataRole.TUNE
                ),
            },
            computations=(mean_squared_error,),
            reuse="never",
        )
    else:
        diagnostic = stage(
            score_split_recovery,
            stage_id="score_split_recovery",
            config=DiagnosticConfig(),
            inputs=inputs,
            outputs={
                "recovery": output(
                    relative_path="recovery.json", data_role=DataRole.BENCHMARK
                ),
                "split_fits": output(
                    relative_path="split_fits.npz", data_role=DataRole.BENCHMARK
                ),
            },
            computations=(cosine_endpoint_mean,),
            reuse="never",
        )
    study = experiment(
        experiment_id=f"cnmf02_{args.kind}_{args.arm}",
        variants=(
            variant(
                f"representation_{args.arm}",
                stages=(diagnostic,),
                estimator=diagnostic.outputs[args.kind],
            ),
        ),
        replicates=(replicate(seed=9),),
    )
    print(
        f"CNMF-02 {args.arm} {args.kind}; upstream consensus {args.consensus_run}.",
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
        raise RuntimeError(f"Secondary grading failed: {run.path}")
    args.receipts.mkdir(parents=True, exist_ok=True)
    receipt.write_text(str(run.path) + "\n")
    print(
        f"CNMF02_SECONDARY {args.arm} {args.kind} {run.run_id} {run.path}", flush=True
    )


if __name__ == "__main__":
    main()
