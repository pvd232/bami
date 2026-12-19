"""Hydrate authenticated candidates and score selected CNMF-02 arms on one GPU.

The two workers use this exact launcher and disjoint arm lists. Each arm
has its own VIPER run, and the candidate bytes are identical to the
previous successful fit. No joint NMF is repeated.
"""

from argparse import ArgumentParser
from pathlib import Path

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
from bami.diagnostics.cnmf_bank_sources import BANKS, INPUTS, hydrate
from bami.diagnostics.cnmf_dixit_grade import REFERENCES
from bami.diagnostics.cnmf_filter_scores import cosine_endpoint_mean
from bami.diagnostics.control_preprocessing import (
    mean_cluster_coverage,
    positive_separation_rate,
    retained_cluster_count,
)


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
