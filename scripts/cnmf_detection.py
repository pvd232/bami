"""Fit first, then publish certified consensus and fidelity for each mechanism."""

import json
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

import torch
from viper import artifact, execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.config import DiagnosticConfig
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import CUDAComputeSpec

from bami.data.cnmf_detection import (
    ARMS,
    DetectionConfig,
    fit_detection_arm,
    score_detection_fidelity,
)
from bami.diagnostics.cnmf_bank_scores import (
    BankConfig,
    fit_shared_consensus,
    score_shared_bank,
)
from bami.diagnostics.cnmf_bank_sources import INPUTS
from bami.diagnostics.cnmf_dixit_grade import REFERENCES
from bami.diagnostics.cnmf_filter_scores import cosine_endpoint_mean
from bami.diagnostics.cnmf_secondary_scores import common_target_mse
from bami.diagnostics.control_preprocessing import (
    mean_cluster_coverage,
    positive_separation_rate,
    retained_cluster_count,
)
from scripts.cnmf_nuisance_scores import hydrate_inputs, load_receipt


def bank_name(mechanism: str) -> str:
    """Keep exploratory mechanism payloads outside prior treatment names."""
    return f"detection_101_{mechanism}"


def fit_detection(treatment: str, untreated_sha256: str) -> tuple[str, str]:
    """Reuse the paired training identity and declared background objective."""
    fit = stage(
        fit_detection_arm,
        stage_id=f"fit_{treatment}",
        config=DetectionConfig(
            library_normalize=True,
            log1p=False,
            variance_scale=True,
            n_restarts=12,
            n_programs=30,
            max_iterations=500,
            untreated_sha256=untreated_sha256,
            mechanism=treatment,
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
        experiment_id=f"cnmf03c_{treatment}_101",
        variants=(
            variant(
                "paired_detection", stages=(fit,), estimator=fit.outputs["candidates"]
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
        raise RuntimeError(f"Detection fit failed: {result.path}")
    print(f"CNMF03C_FIT {result.run_id} {result.path}", flush=True)
    return result.run_id, str(result.path)


def score_arm(treatment: str, source_run: str, digest: str) -> str:
    """Cluster and grade one adjusted bank; evaluate the same development target."""
    candidates = input(
        "candidates",
        path=(INPUTS / f"{bank_name(treatment)}.npz").as_posix(),
        data_role=DataRole.TRAIN,
    )
    consensus = stage(
        fit_shared_consensus,
        stage_id="fit_shared_consensus",
        config=BankConfig(
            candidate_sha256=digest,
            source_run=source_run,
            source_stage=f"fit_{treatment}",
        ),
        inputs={"candidates": candidates},
        outputs={
            "consensus": output(relative_path="consensus.npz", data_role=DataRole.TRAIN)
        },
        reuse="never",
    )
    comparison = stage(
        score_shared_bank,
        stage_id="score_shared_bank",
        config=DiagnosticConfig(),
        inputs={
            "candidates": candidates,
            "consensus": consensus.outputs["consensus"],
            **{
                name: input(
                    name,
                    path=(INPUTS / f"{name}.npz").as_posix(),
                    data_role=DataRole.BENCHMARK,
                )
                for name in REFERENCES
            },
        },
        outputs={
            "scores": output(relative_path="scores.json", data_role=DataRole.BENCHMARK)
        },
        computations=(
            cosine_endpoint_mean,
            mean_cluster_coverage,
            positive_separation_rate,
            retained_cluster_count,
        ),
        reuse="never",
    )
    fidelity = stage(
        score_detection_fidelity,
        stage_id="score_adjusted_fidelity",
        config=DiagnosticConfig(),
        inputs={
            "candidates": candidates,
            "consensus": consensus.outputs["consensus"],
            **{
                name: input(
                    name, path=(INPUTS / f"{file}.npz").as_posix(), data_role=role
                )
                for name, file, role in (
                    ("train", "train", DataRole.TRAIN),
                    ("development", "development", DataRole.TUNE),
                )
            },
        },
        outputs={
            "fidelity": output(relative_path="fidelity.json", data_role=DataRole.TUNE),
            "predictions": output(
                relative_path="predictions.npz", data_role=DataRole.TUNE
            ),
        },
        computations=(common_target_mse,),
        reuse="never",
    )
    study = experiment(
        experiment_id=f"cnmf03c_score_101_{treatment}",
        variants=(
            variant(
                "paired_comparison",
                stages=(consensus, comparison, fidelity),
                estimator=fidelity.outputs["fidelity"],
            ),
        ),
        replicates=(replicate(seed=9),),
    )
    print(
        f"CNMF-03 101 {treatment}: shared consensus, certified scores and fidelity.",
        flush=True,
    )
    result = execution.run(
        plan(
            experiment=study,
            framework="torch",
            compute=CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1),
        )
    )
    if result.status != "succeeded":
        raise RuntimeError(f"Score run failed: {result.path}")
    print(f"CNMF03_SCORE {treatment} {result.run_id} {result.path}", flush=True)
    return str(result.path)


def main() -> None:
    """Resume independently from immutable fit and score receipts."""
    parser = ArgumentParser()
    parser.add_argument("--arms", choices=ARMS, nargs="+", default=list(ARMS))
    parser.add_argument("--kind", choices=("fit", "score", "both"), default="both")
    parser.add_argument("--receipts", type=Path, required=True)
    args = parser.parse_args()
    receipt = load_receipt()
    hydrate_inputs(receipt)
    args.receipts.mkdir(parents=True, exist_ok=True)
    for mechanism in args.arms:
        fit_receipt = args.receipts / f"{mechanism}_fit.json"
        if fit_receipt.exists():
            record = json.loads(fit_receipt.read_text())
            run_id, manifest = record["run_id"], record["manifest"]
        elif args.kind == "score":
            raise ValueError(f"Missing fit receipt for {mechanism}")
        else:
            run_id, manifest = fit_detection(mechanism, receipt["untreated_sha256"])
            fit_receipt.write_text(
                json.dumps({"run_id": run_id, "manifest": manifest}) + "\n"
            )
        raw = artifact(manifest, "candidates", stage=f"fit_{mechanism}").read_bytes()
        digest = sha256(raw).hexdigest()
        path = INPUTS / f"{bank_name(mechanism)}.npz"
        if path.exists() and sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Candidate payload differs: {mechanism}")
        path.write_bytes(raw)
        (args.receipts / f"{mechanism}_candidate.json").write_text(
            json.dumps({"run_id": run_id, "manifest": manifest, "sha256": digest})
            + "\n"
        )
        print(f"CNMF03C_CANDIDATE {mechanism} {run_id} {digest}", flush=True)
    if args.kind == "fit":
        return
    for mechanism in args.arms:
        score_receipt = args.receipts / f"{mechanism}_score.txt"
        if score_receipt.exists():
            continue
        record = json.loads((args.receipts / f"{mechanism}_candidate.json").read_text())
        score_receipt.write_text(
            score_arm(mechanism, record["run_id"], record["sha256"]) + "\n"
        )


if __name__ == "__main__":
    main()
