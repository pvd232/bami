"""Complete the paired 101 intercept-by-nuisance clipping factorial."""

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

from bami.data.cnmf_nuisance import NuisanceFitConfig, fit_nuisance_arm
from bami.diagnostics.cnmf_bank_sources import INPUTS
from scripts.cnmf_nuisance_scores import (
    bank_name,
    hydrate_inputs,
    load_receipt,
    score_arm,
)


def fit_intercept_clip(untreated_sha256: str) -> tuple[str, str]:
    """Reuse the authenticated fitted intercept; set both nuisance slopes to zero."""
    fit = stage(
        fit_nuisance_arm,
        stage_id="fit_intercept_clip",
        config=NuisanceFitConfig(
            library_normalize=True,
            log1p=False,
            variance_scale=True,
            n_restarts=12,
            n_programs=30,
            max_iterations=500,
            untreated_sha256=untreated_sha256,
            treatment="intercept_clip",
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
                relative_path="intercept_clip.npz", data_role=DataRole.TRAIN
            ),
        },
        reuse="never",
    )
    study = experiment(
        experiment_id="cnmf03_intercept_clip_101",
        variants=(
            variant(
                "paired_factorial", stages=(fit,), estimator=fit.outputs["candidates"]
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
        raise RuntimeError(f"Intercept-only fit failed: {result.path}")
    print(f"CNMF03_INTERCEPT_FIT {result.run_id} {result.path}", flush=True)
    return result.run_id, str(result.path)


def main() -> None:
    """Fit once, recover the verified candidates, and run the shared diagnostic."""
    parser = ArgumentParser()
    parser.add_argument("--receipts", type=Path, required=True)
    args = parser.parse_args()
    receipt = load_receipt()
    hydrate_inputs(receipt)
    args.receipts.mkdir(parents=True, exist_ok=True)
    fit_receipt = args.receipts / "intercept_clip_fit.json"
    if fit_receipt.exists():
        record = json.loads(fit_receipt.read_text())
        run_id, manifest = record["run_id"], record["manifest"]
    else:
        run_id, manifest = fit_intercept_clip(receipt["untreated_sha256"])
        fit_receipt.write_text(
            json.dumps({"run_id": run_id, "manifest": manifest}) + "\n"
        )
    raw = artifact(manifest, "candidates", stage="fit_intercept_clip").read_bytes()
    digest = sha256(raw).hexdigest()
    path = INPUTS / f"{bank_name('intercept_clip')}.npz"
    if path.exists() and sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Existing candidate payload does not match verified fit")
    path.write_bytes(raw)
    print(f"CNMF03_INTERCEPT_CANDIDATE {digest}", flush=True)
    score_receipt = args.receipts / "intercept_clip_score.txt"
    if not score_receipt.exists():
        result = score_arm("intercept_clip", run_id, digest)
        score_receipt.write_text(result + "\n")


if __name__ == "__main__":
    main()
