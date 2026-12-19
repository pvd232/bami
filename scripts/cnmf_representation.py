"""Execute CNMF-02 preparation and eight independently published NMF banks."""

from argparse import ArgumentParser
from itertools import product
from pathlib import Path

import torch
from viper import artifact, execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import CUDAComputeSpec
from viper.storage import publication_status

from bami.data.cnmf_representation import (
    ExpressionConfig,
    RepresentationConfig,
    fit_representation,
    prepare_cnmf_expression,
)

DEFAULT_ATLAS_FILE = "inputs/cnmf02-atlas.h5ad"
ARMS = tuple(f"l{l}g{g}s{s}" for l, g, s in product(range(2), repeat=3))


def prepare(atlas_run: str | None, atlas_file: str = DEFAULT_ATLAS_FILE) -> str:
    """Publish the shared training, development, and untouched confirmation data."""
    atlas = (
        input("atlas", path=atlas_file, data_role=DataRole.TRAIN)
        if atlas_run is None
        else artifact(atlas_run, "atlas", stage="download_k562")
    )
    preparation = stage(
        prepare_cnmf_expression,
        stage_id="prepare_cnmf_expression",
        config=ExpressionConfig(),
        inputs={
            "atlas": atlas,
            "gene_exclusions": input(
                "gene_exclusions",
                path="config/control_gene_exclusions.json",
                data_role=DataRole.TRAIN,
            ),
            "immediate_early_genes": input(
                "immediate_early_genes",
                path="config/immediate_early_genes.json",
                data_role=DataRole.TRAIN,
            ),
        },
        outputs={
            "train": output(relative_path="train.npz", data_role=DataRole.TRAIN),
            "development": output(
                relative_path="development.npz", data_role=DataRole.TUNE
            ),
            "confirmation": output(
                relative_path="confirmation.npz", data_role=DataRole.TEST
            ),
            "manifest": output(relative_path="manifest.json", data_role=DataRole.TRAIN),
        },
    )
    print("CNMF-02: preparing shared training-selected gene axis.", flush=True)
    run = execution.run(
        plan(stage=preparation, output="train", framework="numpy", seed=9)
    )
    print(f"Preparation run: {run.run_id}; awaiting publication.", flush=True)
    if run.publication_path is None:
        raise RuntimeError("Missing preparation publication")
    status = publication_status(run.publication_path, wait=True)
    if status.status != "complete":
        raise RuntimeError(status.error)
    print(f"PREPARATION_RUN={run.run_id} ({run.path})", flush=True)
    return str(run.path)


def fit_arm(preparation_run: str, arm: str) -> str:
    """Run one paired candidate fit; publish its bank before proceeding."""
    if arm not in ARMS:
        raise ValueError("Unknown representation")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required for CNMF-02")
    cfg = RepresentationConfig(
        library_normalize=arm[1] == "1",
        log1p=arm[3] == "1",
        variance_scale=arm[5] == "1",
        n_restarts=12,
        n_programs=30,
        max_iterations=500,
    )
    fit = stage(
        fit_representation,
        stage_id="fit_representation",
        config=cfg,
        inputs={
            "train": artifact(preparation_run, "train", stage="prepare_cnmf_expression")
        },
        outputs={
            "candidates": output(
                relative_path="candidates.npz", data_role=DataRole.TRAIN
            )
        },
        reuse="never",
    )
    study = experiment(
        experiment_id=f"cnmf02_{arm}",
        variants=(variant(arm, stages=(fit,), estimator=fit.outputs["candidates"]),),
        replicates=(replicate(seed=9),),
    )
    print(f"CNMF-02: fitting {arm} on {torch.cuda.get_device_name(0)}.", flush=True)
    run = execution.run(
        plan(
            experiment=study,
            framework="torch",
            compute=CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1),
            reproducibility="reproducible",
        )
    )
    print(f"{arm}: run {run.run_id}; awaiting publication.", flush=True)
    if run.publication_path is None:
        raise RuntimeError("Missing candidate publication")
    status = publication_status(run.publication_path, wait=True)
    if status.status != "complete":
        raise RuntimeError(status.error)
    print(f"CANDIDATE_RUN {arm} {run.run_id} {run.path}", flush=True)
    return str(run.path)


def main() -> None:
    """Run preparation, individual arms, or the complete fit tranche."""
    parser = ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    preparation = commands.add_parser("prepare")
    preparation.add_argument("atlas_run", nargs="?")
    preparation.add_argument("--atlas-file", default=DEFAULT_ATLAS_FILE)
    fitting = commands.add_parser("fit")
    fitting.add_argument("preparation_run")
    fitting.add_argument("--arm", choices=ARMS, action="append")
    sweep = commands.add_parser("sweep")
    sweep.add_argument("atlas_run", nargs="?")
    sweep.add_argument("--atlas-file", default=DEFAULT_ATLAS_FILE)
    sweep.add_argument(
        "--receipts",
        type=Path,
        required=True,
        help="External directory for resume references",
    )
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.atlas_run, args.atlas_file)
    elif args.command == "fit":
        for arm in args.arm or ARMS:
            fit_arm(args.preparation_run, arm)
    else:
        args.receipts.mkdir(parents=True, exist_ok=True)
        prepared = args.receipts / "preparation.txt"
        if prepared.exists():
            reference = prepared.read_text().strip()
        else:
            reference = prepare(args.atlas_run, args.atlas_file)
            prepared.write_text(reference + "\n")
        for arm in ARMS:
            receipt = args.receipts / f"{arm}.txt"
            if receipt.exists():
                print(
                    f"{arm}: already published at {receipt.read_text().strip()}",
                    flush=True,
                )
                continue
            receipt.write_text(fit_arm(reference, arm) + "\n")


if __name__ == "__main__":
    main()
