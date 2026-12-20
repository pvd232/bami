"""Fit and score one frozen 101 background representation."""

import json
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

import torch
from viper import artifact, execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import CUDAComputeSpec

from bami.data.cnmf_nuisance import NuisanceFitConfig, Treatment, fit_nuisance_arm
from bami.diagnostics.cnmf_bank_sources import INPUTS
from scripts.cnmf_nuisance_scores import (
    bank_name,
    hydrate_inputs,
    load_receipt,
    score_arm,
)


def fit_background(treatment: Treatment, untreated_sha256: str) -> tuple[str, str]:
    """Reuse the paired training identity and declared background objective."""
    fit = stage(
        fit_nuisance_arm,
        stage_id=f"fit_{treatment}",
        config=NuisanceFitConfig(
            library_normalize=True,
            log1p=False,
            variance_scale=True,
            n_restarts=12,
            n_programs=30,
            max_iterations=500,
            untreated_sha256=untreated_sha256,
            treatment=treatment,
        ),
        inputs={
            "train": input(
                "train",
                path=(INPUTS / "train.npz").as_posix(),
                data_role=DataRole.TRAIN,
            ),
            "coefficients": input(
                "coefficients",
                path=(INPUTS / "coefficients_101.npz").as_posix(),
                data_role=DataRole.TRAIN,
            ),
        },
        outputs={
            "candidates": output(
                relative_path=f"{treatment}.npz", data_role=DataRole.TRAIN
            ),
        },
        reuse="never",
    )
    study = experiment(
        experiment_id=f"cnmf03b_{treatment}_101",
        variants=(
            variant(
                "paired_background", stages=(fit,), estimator=fit.outputs["candidates"]
            ),
        ),
        replicates=(replicate(seed=9),),
    )
    result = execution.run(
        plan(
            experiment=study,
            framework="torch",
            compute=CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1),
            reproducibility="reproducible",
        )
    )
    if result.status != "succeeded":
        raise RuntimeError(f"Background fit failed: {result.path}")
    print(f"CNMF03B_FIT {result.run_id} {result.path}", flush=True)
    return result.run_id, str(result.path)


def main() -> None:
    """Fit once, recover the verified candidates, and run the shared diagnostic."""
    parser = ArgumentParser()
    parser.add_argument(
        "--arm",
        choices=("poisson_clip", "signed_channels", "learned_background"),
        required=True,
    )
    parser.add_argument("--kind", choices=("fit", "score", "both"), default="both")
    parser.add_argument("--receipts", type=Path, required=True)
    args = parser.parse_args()
    treatment: Treatment = args.arm
    receipt = load_receipt()
    hydrate_inputs(receipt)
    args.receipts.mkdir(parents=True, exist_ok=True)
    fit_receipt = args.receipts / f"{treatment}_fit.json"
    if fit_receipt.exists():
        record = json.loads(fit_receipt.read_text())
        run_id, manifest = record["run_id"], record["manifest"]
    else:
        if args.kind == "score":
            raise ValueError("No verified fit receipt exists")
        run_id, manifest = fit_background(treatment, receipt["untreated_sha256"])
        fit_receipt.write_text(
            json.dumps({"run_id": run_id, "manifest": manifest}) + "\n"
        )
    raw = artifact(manifest, "candidates", stage=f"fit_{treatment}").read_bytes()
    digest = sha256(raw).hexdigest()
    path = INPUTS / f"{bank_name(treatment)}.npz"
    if path.exists() and sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Existing candidate payload does not match verified fit")
    path.write_bytes(raw)
    print(f"CNMF03B_CANDIDATE {digest}", flush=True)
    if args.kind == "fit":
        return
    score_receipt = args.receipts / f"{treatment}_score.txt"
    if not score_receipt.exists():
        result = score_arm(treatment, run_id, digest)
        score_receipt.write_text(result + "\n")


if __name__ == "__main__":
    main()
