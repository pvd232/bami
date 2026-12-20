"""Review the three-arm VIPER graph from the BAMI root.

    python scripts/hopfield/run.py
    python scripts/hopfield/run.py --resolve
    python scripts/hopfield/run.py --execute --device cuda --workers 8

The journal lists producing runs. The default checks the graph offline.
Resolution binds catalog artifacts. Only --execute starts the experiment.
"""

import json
from argparse import ArgumentParser

from viper import artifact, execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.metrics import measure
from viper.metrics import min as minimize
from viper.outputs import output
from viper.roles import DataRole
from viper.storage import publication_status

from bami.data.atlas import K562_DOWNLOAD
from bami.hopfield.cohort import prepare
from bami.hopfield.project import BANKS, Arm, pinned_run, project
from bami.hopfield.response import SEED, responses
from bami.hopfield.retrieval import (
    Training,
    compare,
    fit,
    fit_mse,
    read_state,
    tune_mean,
)

SOURCES = {
    "slim_atlas": ("01MA7BHKNKKQJR1FBTFWGSFT2H", "register_response_sources"),
    "response_panel": ("01MA7BHKNKKQJR1FBTFWGSFT2H", "register_response_sources"),
    "gene_catalog": ("01MA8M20VD0QMW1VEKM1NTSPXP", "build_gene_catalog"),
    "annotation_matrix": ("01MA8M20VD0QMW1VEKM1NTSPXP", "build_annotation_matrix"),
}


def study(device, workers, *, resolve):
    """Construct a common cohort and three separate fit procedures."""

    def source(name, run, producer):
        if resolve:
            return artifact(pinned_run(run), name, stage=producer)
        return input(name, path=f"inputs/{run}/{name}", data_role=DataRole.TRAIN)

    def product(path, loader=None):
        # Every derived file belongs to a run that can see TUNE features.
        return output(relative_path=path, data_role=DataRole.TUNE, loader=loader)

    # 1. Read original barcodes, split, normalized responses and the shared panel.
    inputs = {key: source(key, *ref) for key, ref in SOURCES.items()}
    inputs["atlas"] = K562_DOWNLOAD.outputs["atlas"]
    inputs["rico_partition_source"] = input(
        "rico_partition_source",
        path="config/rico_gene_partitions.json",
        data_role=DataRole.TRAIN,
    )
    inputs["candidates"] = source("candidates", BANKS["nb10_full"].fit, "fit_nb10_full")
    cohort = stage(
        prepare,
        stage_id="prepare_cohort",
        inputs=inputs,
        outputs={"cohort": product("cohort.h5")},
    )
    shared = cohort.outputs["cohort"]
    stages = [K562_DOWNLOAD, cohort]
    comparison = {}
    for name, bank in BANKS.items():
        # 2. Recover exact coordinates, then construct the FIT cell dictionary.
        config = Arm(name=name, device=device, workers=workers)
        projection = stage(
            project,
            stage_id=f"project_{name}",
            config=config,
            inputs={
                "cohort": shared,
                "candidates": source("candidates", bank.fit, f"fit_{name}"),
                "consensus": source(
                    "consensus", bank.consensus, "fit_shared_consensus"
                ),
            },
            outputs={"projection": product("projection.h5")},
            file_access="unrestricted",
            reuse="never",
        )
        response = stage(
            responses,
            stage_id=f"responses_{name}",
            config=config,
            inputs={"cohort": shared, "projection": projection.outputs["projection"]},
            outputs={"dictionary": product("dictionary.h5")},
        )
        dictionary = response.outputs["dictionary"]
        # 3. Record an AdamW checkpoint and its measured FIT objective each arm.
        mse = measure(fit_mse)
        training = stage(
            fit,
            stage_id=f"retrieve_{name}",
            config=Training(device=device),
            inputs={"cohort": shared, "dictionary": dictionary},
            outputs={
                "model": product("model.h5"),
                "resume_state": product("resume_state.pt", read_state),
            },
            computations=(mse,),
            objective=minimize(mse),
        )
        stages.extend((projection, response, training))
        comparison[f"{name}_dictionary"] = dictionary
        comparison[f"{name}_model"] = training.outputs["model"]
    # 4. Pair the same TUNE genes across all arms in one terminal diagnostic.
    final = stage(
        compare,
        stage_id="compare_tune",
        inputs=comparison,
        computations=(tune_mean,),
        outputs={"comparison": product("comparison.json")},
    )
    return experiment(
        experiment_id="exact_nnls_hopfield",
        variants=(
            variant(
                "paired", stages=(*stages, final), estimator=final.outputs["comparison"]
            ),
        ),
        replicates=(replicate(seed=SEED),),
    )


def main():
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--resolve", action="store_true")
    mode.add_argument("--execute", action="store_true")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    graph = study(args.device, args.workers, resolve=args.resolve or args.execute)
    print(*graph.variants["paired"].stages, sep="\n", flush=True)
    if not args.execute:
        return

    # 5. Replay proofs, compile the native tools, and run the resolved graph.
    from verify import build

    build()
    compute = None
    if args.device == "cuda":
        import torch
        from viper.runtime import CUDAComputeSpec

        compute = CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1)
    run = execution.run(
        plan(
            experiment=graph,
            framework="torch",
            compute=compute,
            reproducibility="reproducible",
        )
    )
    print(run.path, flush=True)
    if (
        run.publication_path is None
        or publication_status(run.publication_path).status != "complete"
    ):
        raise RuntimeError("VIPER publication incomplete")
    print(json.dumps(json.loads(run.output.read_bytes())["ranking"]))


if __name__ == "__main__":
    main()
