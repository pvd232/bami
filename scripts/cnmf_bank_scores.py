"""Hydrate authenticated candidates and score selected CNMF-02 arms on one GPU.

The two workers use this exact launcher and disjoint arm lists. Each arm
has its own VIPER run, and the candidate bytes are identical to the
previous successful fit. No joint NMF is repeated.
"""

import json
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from typing import NamedTuple
from urllib.parse import quote
from urllib.request import Request, urlopen

import torch
from viper import execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.config import DiagnosticConfig
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import CUDAComputeSpec

from bami.diagnostics.cnmf_bank_scores import (
    BankConfig,
    fit_shared_consensus,
    score_shared_bank,
)
from bami.diagnostics.cnmf_dixit_grade import REFERENCES
from bami.diagnostics.cnmf_filter_scores import cosine_endpoint_mean
from bami.diagnostics.control_preprocessing import (
    mean_cluster_coverage,
    positive_separation_rate,
    retained_cluster_count,
)


class Source(NamedTuple):
    run: str
    digest: str


BANKS: dict[str, Source] = {
    "000": Source(
        "01MA7PN87DXJFVM904TRXTNVPS",
        "3b7e51f2ff8e10cfbb02d38bee1ac6666377630425aadcd9ba3945600f5ed1d8",
    ),
    "001": Source(
        "01MA7R9AP63QY2NRWS7BN83AXB",
        "5272d9fc4b5d23c0293b5e2673c61c089ff969764ec9e4a5ed39151649cea7c1",
    ),
    "010": Source(
        "01MA7RKD4NN4HYB0S33AFA7AHF",
        "b379d36e946c863244df57fcca39e833379e7389684a9627e6150c015960d5d5",
    ),
    "011": Source(
        "01MA7RRB6CMFQWB1Y20HZJCDPS",
        "b541a0c3ef3a74154ff8023d2e4a8fb7e27dda55267a53b819c7f1d0996da998",
    ),
    "100": Source(
        "01MA7RZXCN0E2A3RT2VNK89KQK",
        "950de9272bbef314659074400b6e4a4b93da8513a7969eceb0d941edb6be2cfa",
    ),
    "101": Source(
        "01MA7S7X3TNGKFYCSGD18ZR8EJ",
        "29fa30215c761db2f5af87764ea8f03a0875a9861baeeb8442e3a41eca8188d7",
    ),
    "110": Source(
        "01MA7SGGKW9WKM5Q1V9X9P96XT",
        "0a38333c385995ca7f48d318d32df0991f768279a41344cc54dbcbb40ec494a4",
    ),
    "111": Source(
        "01MA7SSFBHX5ZT2NBRXNKSXDTT",
        "ad7ad7b43f42c505263c18d28f5bee4f03aafa52777ed92936f1248be78a15cb",
    ),
}
INPUTS = Path("inputs/cnmf02_scores")
BUCKET = "bami-viper-495543090294"
PREFIX = "viper/pvd232/bami_fresh_20261214/blobs/"


def recover_file(name: str, digest: str, token: str) -> None:
    """Restore only the immutable blob named in the authenticated source inventory."""
    path = INPUTS / f"{name}.npz"
    if path.exists() and sha256(path.read_bytes()).hexdigest() == digest:
        return
    url = f"https://storage.googleapis.com/storage/v1/b/{BUCKET}/o/{quote(PREFIX + digest, safe='')}?alt=media"
    with urlopen(
        Request(url, headers={"Authorization": f"Bearer {token}"}), timeout=60
    ) as response:
        raw = response.read()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"Wrong content: {name}")
    partial = path.with_suffix(".partial")
    partial.write_bytes(raw)
    partial.replace(path)
    print(f"Authenticated {name}: {len(raw):,} bytes.", flush=True)


def hydrate(arms: list[str]) -> None:
    """Recover small verified bank and reference archives without catalog-wide sync."""
    INPUTS.mkdir(parents=True, exist_ok=True)
    req = Request(
        "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token",
        headers={"Metadata-Flavor": "Google"},
    )
    with urlopen(req, timeout=10) as response:
        token: str = json.load(response)["access_token"]
    files = {
        **{arm: BANKS[arm].digest for arm in arms},
        **{name: ref["sha256"] for name, ref in REFERENCES.items()},
    }
    with ThreadPoolExecutor(max_workers=6) as pool:
        tasks = [
            pool.submit(recover_file, name, digest, token)
            for name, digest in files.items()
        ]
        for task in tasks:
            task.result()


def score_arm(arm: str) -> str:
    """Fit the two consensus variants and launch their shared grade in VIPER."""
    source = BANKS[arm]
    candidates = input(
        "candidates", path=(INPUTS / f"{arm}.npz").as_posix(), data_role=DataRole.TRAIN
    )
    consensus = stage(
        fit_shared_consensus,
        stage_id="fit_shared_consensus",
        config=BankConfig(candidate_sha256=source.digest, source_run=source.run),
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
    study = experiment(
        experiment_id=f"cnmf02_score_{arm}",
        variants=(
            variant(
                f"representation_{arm}",
                stages=(consensus, comparison),
                estimator=comparison.outputs["scores"],
            ),
        ),
        replicates=(replicate(seed=9),),
    )
    print(f"CNMF-02 {arm}: shared certified scoring.", flush=True)
    run = execution.run(
        plan(
            experiment=study,
            framework="torch",
            compute=CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1),
        )
    )
    if run.status != "succeeded":
        raise RuntimeError(f"Score run failed: {run.path}")
    print(f"CNMF02_SCORE {arm} {run.run_id} {run.path}", flush=True)
    return str(run.path)


def main() -> None:
    """Run explicit disjoint arm lists; persist one receipt per successful arm."""
    parser = ArgumentParser()
    parser.add_argument("--arms", nargs="+", choices=tuple(BANKS), required=True)
    parser.add_argument("--receipts", type=Path, required=True)
    args = parser.parse_args()
    hydrate(args.arms)
    args.receipts.mkdir(parents=True, exist_ok=True)
    for arm in args.arms:
        receipt = args.receipts / f"{arm}.txt"
        if receipt.exists():
            print(
                f"{arm}: existing verified-run receipt {receipt.read_text().strip()}",
                flush=True,
            )
            continue
        receipt.write_text(score_arm(arm) + "\n")


if __name__ == "__main__":
    main()
