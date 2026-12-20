"""Score authenticated CNMF-03 banks with the frozen CNMF-02 metric policy."""

import json
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from typing import TypedDict, cast
from urllib.request import Request, urlopen

import torch
from viper import artifact, execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.config import DiagnosticConfig
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import CUDAComputeSpec

from bami.data.cnmf_nuisance import DEVELOPMENT_SHA256, TRAIN_SHA256
from bami.diagnostics.cnmf_bank_scores import (
    BankConfig,
    fit_shared_consensus,
    score_shared_bank,
)
from bami.diagnostics.cnmf_bank_sources import INPUTS, hydrate, recover_file
from bami.diagnostics.cnmf_dixit_grade import REFERENCES
from bami.diagnostics.cnmf_filter_scores import cosine_endpoint_mean
from bami.diagnostics.cnmf_nuisance_scores import score_adjusted_fidelity
from bami.diagnostics.cnmf_secondary_scores import (
    common_target_mse,
    score_split_recovery,
)
from bami.diagnostics.control_preprocessing import (
    mean_cluster_coverage,
    positive_separation_rate,
    retained_cluster_count,
)

TREATMENTS = ("remove_shift", "remove_clip", "preserve_shift", "preserve_clip")


class ArtifactRecord(TypedDict):
    stage: str
    artifact: str
    sha256: str


class FitRecord(TypedDict):
    run_id: str
    manifest: str
    artifacts: list[ArtifactRecord]


class Receipt(TypedDict):
    representation: str
    untreated_sha256: str
    nuisance: FitRecord
    fit: FitRecord


def bank_name(treatment: str) -> str:
    """Give each treatment its own byte-authenticated local input."""
    return f"nuisance_101_{treatment}"


def load_receipt() -> Receipt:
    """Read the committed, independently verified upstream artifact inventory."""
    path = Path("experiments/cnmf_nuisance/worker_b_receipts.json")
    receipt = cast(Receipt, json.loads(path.read_text()))
    if receipt["representation"] != "101":
        raise ValueError("Wrong representation inventory")
    return receipt


def hydrate_inputs(receipt: Receipt) -> dict[str, str]:
    """Restore only small exact payloads; no atlas or NMF fit is repeated."""
    hydrate([])
    digests = {
        row["stage"].removeprefix("fit_"): row["sha256"]
        for row in receipt["fit"]["artifacts"]
    }
    sources = {bank_name(t): digests[t] for t in TREATMENTS}
    sources.update(
        {
            "coefficients_101": digests["nuisance_coefficients"],
            "train": TRAIN_SHA256,
            "development": DEVELOPMENT_SHA256,
            **{
                row["artifact"]: row["sha256"]
                for row in receipt["nuisance"]["artifacts"]
            },
        }
    )
    request = Request(
        "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token",
        headers={"Metadata-Flavor": "Google"},
    )
    with urlopen(request, timeout=10) as response:
        token: str = json.load(response)["access_token"]
    with ThreadPoolExecutor(max_workers=6) as pool:
        tasks = [
            pool.submit(recover_file, name, digest, token)
            for name, digest in sources.items()
        ]
        for task in tasks:
            task.result()
    return digests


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
        score_adjusted_fidelity,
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
                    ("coefficients", "coefficients_101", DataRole.TRAIN),
                    ("train_nuisance", "train_nuisance", DataRole.TRAIN),
                    ("development_nuisance", "development_nuisance", DataRole.TUNE),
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
        experiment_id=f"cnmf03_score_101_{treatment}",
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


def recovery_arm(treatment: str, score_manifest: str) -> str:
    """Reuse the completed consensus; evaluate the exact same 32 restart halves."""
    result = artifact(
        score_manifest, "consensus", stage="fit_shared_consensus"
    ).read_bytes()
    summary = json.loads(
        artifact(score_manifest, "scores", stage="score_shared_bank").read_bytes()
    )
    if sha256(result).hexdigest() != summary["consensus_sha256"]:
        raise ValueError("Consensus identity differs from the verified score")
    path = INPUTS / f"nuisance_consensus_101_{treatment}.npz"
    path.write_bytes(result)
    diagnostic = stage(
        score_split_recovery,
        stage_id="score_split_recovery",
        config=DiagnosticConfig(),
        inputs={
            "candidates": input(
                "candidates",
                path=(INPUTS / f"{bank_name(treatment)}.npz").as_posix(),
                data_role=DataRole.TRAIN,
            ),
            "consensus": input(
                "consensus", path=path.as_posix(), data_role=DataRole.TRAIN
            ),
        },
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
        experiment_id=f"cnmf03_recovery_101_{treatment}",
        variants=(
            variant(
                "paired_comparison",
                stages=(diagnostic,),
                estimator=diagnostic.outputs["recovery"],
            ),
        ),
        replicates=(replicate(seed=9),),
    )
    print(f"CNMF-03 101 {treatment}: 32 complementary splits.", flush=True)
    run = execution.run(
        plan(
            experiment=study,
            framework="torch",
            compute=CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1),
        )
    )
    if run.status != "succeeded":
        raise RuntimeError(f"Recovery failed: {run.path}")
    print(f"CNMF03_RECOVERY {treatment} {run.run_id} {run.path}", flush=True)
    return str(run.path)


def main() -> None:
    """Launch explicit treatment arms; persist independent verified terminal receipts."""
    parser = ArgumentParser()
    parser.add_argument("--kind", choices=("score", "recovery"), required=True)
    parser.add_argument("--treatments", nargs="+", choices=TREATMENTS, required=True)
    parser.add_argument("--receipts", type=Path, required=True)
    args = parser.parse_args()
    receipt = load_receipt()
    digests = hydrate_inputs(receipt)
    args.receipts.mkdir(parents=True, exist_ok=True)
    for treatment in args.treatments:
        result_receipt = args.receipts / f"{treatment}_{args.kind}.txt"
        if result_receipt.exists():
            print(f"Existing receipt: {result_receipt.read_text().strip()}", flush=True)
            continue
        if args.kind == "score":
            result = score_arm(treatment, receipt["fit"]["run_id"], digests[treatment])
        else:
            manifest = (args.receipts / f"{treatment}_score.txt").read_text().strip()
            result = recovery_arm(treatment, manifest)
        result_receipt.write_text(result + "\n")


if __name__ == "__main__":
    main()
