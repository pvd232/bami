"""Launch common CNMF-03 nuisance preparation or one paired representation block."""

from argparse import ArgumentParser
from pathlib import Path

import torch
from viper import artifact, execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import CUDAComputeSpec

from bami.data.cnmf_nuisance import (
    CoefficientConfig,
    NuisanceFitConfig,
    Treatment,
    fit_nuisance_arm,
    fit_nuisance_coefficients,
    prepare_development_nuisance,
    prepare_nuisance,
)
from bami.data.cnmf_representation import ExpressionConfig

INPUTS = Path("inputs/cnmf03")
TREATMENTS: tuple[Treatment, ...] = (
    "remove_shift",
    "remove_clip",
    "preserve_shift",
    "preserve_clip",
)


def prepare() -> None:
    """Build separate train and development stages with explicit role direction."""
    atlas = input(
        "atlas", path=(INPUTS / "atlas.h5ad").as_posix(), data_role=DataRole.TRAIN
    )
    ieg = input(
        "immediate_early_genes",
        path="config/immediate_early_genes.json",
        data_role=DataRole.TRAIN,
    )
    preparation = stage(
        prepare_nuisance,
        stage_id="prepare_nuisance",
        config=ExpressionConfig(),
        inputs={
            "atlas": atlas,
            "train": input(
                "train",
                path=(INPUTS / "train.npz").as_posix(),
                data_role=DataRole.TRAIN,
            ),
            "immediate_early_genes": ieg,
        },
        outputs={
            "train_nuisance": output(
                relative_path="train_nuisance.npz", data_role=DataRole.TRAIN
            ),
        },
        reuse="never",
    )
    development = stage(
        prepare_development_nuisance,
        stage_id="prepare_development_nuisance",
        config=ExpressionConfig(),
        inputs={
            "atlas": atlas,
            "development": input(
                "development",
                path=(INPUTS / "development.npz").as_posix(),
                data_role=DataRole.TUNE,
            ),
            "immediate_early_genes": ieg,
            "train_nuisance": preparation.outputs["train_nuisance"],
        },
        outputs={
            "development_nuisance": output(
                relative_path="development_nuisance.npz", data_role=DataRole.TUNE
            ),
        },
        reuse="never",
    )
    study = experiment(
        experiment_id="cnmf03_nuisance_preparation",
        variants=(
            variant(
                "shared_measurements",
                stages=(preparation, development),
                estimator=development.outputs["development_nuisance"],
            ),
        ),
        replicates=(replicate(seed=9),),
    )
    print("CNMF-03: preparing shared nuisance measurements.", flush=True)
    run = execution.run(plan(experiment=study, framework="numpy"))
    if run.status != "succeeded":
        raise RuntimeError(f"Shared preparation failed: {run.path}")
    print(f"NUISANCE_RUN {run.run_id} {run.path}", flush=True)


def fit_block(
    arm: str, untreated_sha256: str, nuisance_run: str, untreated_file: Path
) -> None:
    """Freeze one coefficient stage and four independently addressable fit stages.

    The CLI requires an explicit selected representation and the authenticated
    corresponding untreated archive. Selection never happens in this launcher.
    """
    if arm not in tuple(
        f"l{l}g{g}s{s}" for l in range(2) for g in range(2) for s in range(2)
    ):
        raise ValueError("Unknown expression representation")
    if not torch.cuda.is_available():
        raise RuntimeError("CNMF-03 requires CUDA")

    cfg = CoefficientConfig(
        library_normalize=arm[1] == "1",
        log1p=arm[3] == "1",
        variance_scale=arm[5] == "1",
        n_restarts=12,
        n_programs=30,
        max_iterations=500,
        untreated_sha256=untreated_sha256,
    )
    train = input(
        "train", path=(INPUTS / "train.npz").as_posix(), data_role=DataRole.TRAIN
    )
    coefficient = stage(
        fit_nuisance_coefficients,
        stage_id="fit_nuisance_coefficients",
        config=cfg,
        inputs={
            "train": train,
            "train_nuisance": artifact(
                nuisance_run, "train_nuisance", stage="prepare_nuisance"
            ),
            "untreated": input(
                "untreated", path=untreated_file.as_posix(), data_role=DataRole.TRAIN
            ),
        },
        outputs={
            "coefficients": output(
                relative_path="coefficients.npz", data_role=DataRole.TRAIN
            )
        },
        reuse="never",
    )
    fit_stages = []
    for treatment in TREATMENTS:
        adjusted = stage(
            fit_nuisance_arm,
            stage_id=f"fit_{treatment}",
            config=NuisanceFitConfig(
                library_normalize=cfg.library_normalize,
                log1p=cfg.log1p,
                variance_scale=cfg.variance_scale,
                n_restarts=cfg.n_restarts,
                n_programs=cfg.n_programs,
                max_iterations=cfg.max_iterations,
                untreated_sha256=untreated_sha256,
                treatment=treatment,
            ),
            inputs={
                "train": train,
                "coefficients": coefficient.outputs["coefficients"],
            },
            outputs={
                "candidates": output(
                    relative_path=f"{treatment}.npz", data_role=DataRole.TRAIN
                )
            },
            reuse="never",
        )
        fit_stages.append(adjusted)
    study = experiment(
        experiment_id=f"cnmf03_{arm}",
        variants=(
            variant(
                "paired_nuisance",
                stages=(coefficient, *fit_stages),
                estimator=fit_stages[-1].outputs["candidates"],
            ),
        ),
        replicates=(replicate(seed=9),),
    )
    run = execution.run(
        plan(
            experiment=study,
            framework="torch",
            compute=CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1),
            reproducibility="reproducible",
        )
    )
    if run.status != "succeeded":
        raise RuntimeError(f"Nuisance block failed: {run.path}")
    print(f"NUISANCE_BLOCK {arm} {run.run_id} {run.path}", flush=True)


def main() -> None:
    """Expose the shared preparation and explicitly selected fit block."""
    parser = ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare")
    fitting = commands.add_parser("fit")
    fitting.add_argument("arm")
    fitting.add_argument("untreated_sha256")
    fitting.add_argument("nuisance_run")
    fitting.add_argument("untreated_file", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare()
    else:
        fit_block(
            args.arm, args.untreated_sha256, args.nuisance_run, args.untreated_file
        )


if __name__ == "__main__":
    main()
