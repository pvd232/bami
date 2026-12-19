"""Fit one independent representation, then compare its cell states to BAMI.

Run from the repository root, with the earlier source artifacts recoverable::

    uv run python scripts/data/ablate_dixit_embeddings.py ae 10 --seed 9 --device cuda
    uv run python scripts/data/ablate_dixit_embeddings.py scvi 10 --seed 9 --device cuda
    uv run python scripts/data/ablate_dixit_embeddings.py ica 10 --seed 9
    uv run python scripts/data/ablate_dixit_embeddings.py diffusion 10 --seed 9

The saved reference run supplies the original variable gene panel. The
download run supplies raw wild-type counts; the recovered-consensus run
supplies the 25 fixed BAMI programs exclusively to the comparison stage.
"""

from argparse import ArgumentParser

from viper import artifact, execution
from viper.authoring import experiment, plan, replicate, stage, variant
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import ComputeSpec, CUDAComputeSpec

from bami.data.dixit_nonlinear_embeddings import (
    RANKS,
    SEEDS,
    DixitEmbeddingConfig,
    compare_dixit_embedding,
    fit_dixit_embedding,
)


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("method", choices=("pca", "ica", "diffusion", "ae", "scvi"))
    parser.add_argument("rank", type=int, choices=RANKS)
    parser.add_argument("--seed", type=int, choices=SEEDS, default=9)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    args = parser.parse_args()
    neural = args.method in ("ae", "scvi")
    if args.device == "cuda" and not neural:
        parser.error("CUDA is reserved for the neural embedding arms")

    # 1. Resolve verified source artifacts by their exact producing runs.
    counts = artifact("01MA7ABV14AD01BTJ1HYCMBZ3Z", "wild_type_counts")
    reference = artifact("01MA7AFZMWRN2XCRRJFTGAY93B", "state_signatures")
    programs = artifact(
        "01MA77GT6JBW0Z1DBYG8EPY1GG",
        "consensus_programs",
        stage="recover_clipped_consensus",
    )

    def benchmark(path):
        return output(relative_path=path, data_role=DataRole.BENCHMARK)

    # 2. Freeze the model configuration and publish coordinates and fit audit.
    # The fit stage receives no BAMI program artifact.
    fit = stage(
        fit_dixit_embedding,
        stage_id="fit_dixit_embedding",
        config=DixitEmbeddingConfig(
            method=args.method, rank=args.rank, seed=args.seed, device=args.device
        ),
        inputs={"wild_type_counts": counts, "state_reference": reference},
        outputs={
            "embedding": benchmark("embedding.npz"),
            "embedding_audit": benchmark("embedding_audit.json"),
        },
    )

    # 3. Bind the newly fitted representation to the existing comparison.
    # The same fit feeds all neighborhood sizes, avoiding redundant training.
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

    # 4. Declare the experiment and explicitly select the compute backend.
    compute: ComputeSpec = "cpu"
    if args.device == "cuda":
        import torch

        if not torch.cuda.is_available():
            raise RuntimeError("The selected CUDA device is unavailable")
        compute = CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1)
    arm = f"{args.method}_d{args.rank}_s{args.seed}"
    study = experiment(
        experiment_id=f"dixit_embedding_{arm}_{args.device}",
        variants=(
            variant(
                arm,
                stages=(fit, compare),
                estimator=compare.outputs["ablation_summary"],
            ),
        ),
        replicates=(replicate(seed=args.seed),),
    )
    result = execution.run(
        plan(
            experiment=study, framework="torch" if neural else "numpy", compute=compute
        )
    )
    print(result.path)
    print("RUN_ID:", result.run_id)


if __name__ == "__main__":
    main()
