"""Declare and execute the Dixit method × rank × replicate factorial.

Run all 75 fits on the appropriate CPU/CUDA backend::

    uv run python scripts/data/ablate_dixit_embeddings.py --device cuda

Select a method or a single cell without changing the declared design::

    uv run python scripts/data/ablate_dixit_embeddings.py ae --device cuda
    uv run python scripts/data/ablate_dixit_embeddings.py ae 10 --seed 9 --device cuda
"""

from argparse import ArgumentParser
from collections.abc import Mapping

from viper import artifact, execution
from viper.authoring import (
    VariantDraft,
    expand,
    experiment,
    factor,
    matrix,
    replicate,
    stage,
    variant,
)
from viper.outputs import OutputDraft, output
from viper.roles import DataRole
from viper.runtime import (
    ComputeSpec,
    CUDAComputeSpec,
    NumPyRandomnessSpec,
    NumPyReproducibilitySpec,
    RuntimeSpec,
    resolve_execution_policy,
)

from bami.data.dixit_nonlinear_embeddings import (
    RANKS,
    SEEDS,
    DixitEmbeddingConfig,
    compare_dixit_embedding,
    fit_dixit_embedding,
)

METHODS = ("pca", "ica", "diffusion", "ae", "scvi")
NEURAL_METHODS = ("ae", "scvi")


def benchmark(path: str) -> OutputDraft:
    """Publish a path relative to its owning stage, as benchmark evidence."""
    return output(relative_path=path, data_role=DataRole.BENCHMARK)


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("method", nargs="?", choices=("all", *METHODS))
    parser.add_argument("rank", nargs="?", type=int, choices=RANKS)
    parser.add_argument("--seed", type=int, choices=SEEDS)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--plan-only", action="store_true")
    args = parser.parse_args()

    # Resolve the three frozen sources once. Only comparison sees BAMI.
    counts = artifact("01MA7ABV14AD01BTJ1HYCMBZ3Z", "wild_type_counts")
    reference = artifact("01MA7AFZMWRN2XCRRJFTGAY93B", "state_signatures")
    programs = artifact(
        "01MA77GT6JBW0Z1DBYG8EPY1GG",
        "consensus_programs",
        stage="recover_clipped_consensus",
    )
    factors = (
        factor("method", levels=METHODS),
        factor("rank", levels=tuple(f"d{rank}" for rank in RANKS)),
    )

    def make_variant(levels: Mapping[str, str]) -> VariantDraft:
        """One method/rank cell; each seed receives a fresh independent fit."""
        method = levels["method"]
        rank = int(levels["rank"][1:])
        config = DixitEmbeddingConfig.model_validate(
            {
                "method": method,
                "rank": rank,
                "device": args.device if method in NEURAL_METHODS else "cpu",
            }
        )
        fit = stage(
            fit_dixit_embedding,
            stage_id="fit_dixit_embedding",
            config=config,
            inputs={"wild_type_counts": counts, "state_reference": reference},
            outputs={
                "embedding": benchmark("embedding.npz"),
                "embedding_audit": benchmark("embedding_audit.json"),
            },
            reuse="never",
        )
        # Reuse each fit's coordinates for every frozen neighborhood size.
        compare = stage(
            compare_dixit_embedding,
            stage_id="compare_dixit_embedding",
            inputs={
                "wild_type_counts": counts,
                "state_reference": reference,
                "fit": programs,
                "embedding": fit.outputs["embedding"],
                "embedding_audit": fit.outputs["embedding_audit"],
            },
            outputs={
                "ablation_summary": benchmark("ablation_summary.csv"),
                "ablation_similarity": benchmark("ablation_similarity.csv"),
                "ablation_states": benchmark("ablation_states.npz"),
                "ablation_audit": benchmark("ablation_audit.json"),
                "ablation_heatmap": benchmark("ablation_heatmap.png"),
            },
        )
        return variant(
            f"{method}_{levels['rank']}",
            levels=levels,
            stages=(fit, compare),
            estimator=compare.outputs["ablation_summary"],
        )

    study = experiment(
        experiment_id=f"dixit_embedding_factorial_{args.device}",
        factors=factors,
        variants=matrix(factors, make_variant),
        replicates=tuple(replicate(seed=seed) for seed in SEEDS),
    )

    # Retain the complete experiment in every expanded plan. Group variants
    # by compute/runtime because Viper applies one runtime policy per expansion.
    selected = tuple(
        (vid, draft)
        for vid, draft in study.variants.items()
        if (args.method in (None, "all") or draft.levels["method"] == args.method)
        and (args.rank is None or draft.levels["rank"] == f"d{args.rank}")
    )
    replicates = (f"seed_{args.seed}",) if args.seed is not None else None
    randomness = NumPyRandomnessSpec(
        generators={"fit_seed": "PCG64"}, capture_legacy_global=True
    )
    print(
        f"Design: {len(study.variants)} variants × {len(study.replicates)} replicates"
    )
    plans = []
    for neural in (False, True):
        ids = tuple(
            vid
            for vid, draft in selected
            if (draft.levels["method"] in NEURAL_METHODS) == neural
        )
        if not ids:
            continue
        compute: ComputeSpec = "cpu"
        runtime: RuntimeSpec
        if neural:
            _, preset = resolve_execution_policy("reproducible")
            runtime = preset.model_copy(update={"numpy_randomness": randomness})
            if args.device == "cuda":
                import torch

                if not torch.cuda.is_available():
                    raise RuntimeError("The selected CUDA device is unavailable")
                compute = CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1)
        else:
            runtime = NumPyReproducibilitySpec(threads=4, numpy_randomness=randomness)

        plans.extend(
            expand(
                study,
                compute=compute,
                runtime=runtime,
                variants=ids,
                replicates=replicates,
            )
        )
    print(f"Selected {len(plans)} runs")
    if args.plan_only:
        for draft in plans:
            print(draft.variant, draft.replicate, draft.run_id)
        return

    # Sequential runs prevent GPU resource contention and preserve every
    # independent outcome, including failures and unexecuted cells.
    batch = execution.run_many(plans, max_concurrency=1, stop_on_failure=True)
    for run in batch.runs:
        print(run.variant_id, run.replicate_id, run.run_id, run.status)
        if run.result is not None:
            print(run.result.path)
        if run.failure is not None:
            print(run.failure)
    if any(run.status != "succeeded" for run in batch.runs):
        raise RuntimeError(
            "Factorial execution incomplete; inspect the listed outcomes"
        )


if __name__ == "__main__":
    main()
