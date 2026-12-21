"""Run both saved Linear Double transforms through the same NMF and consensus.

From the repository root run
python -c 'from experiments.linear_double_programs.fit import run; run()'
"""

import json
from hashlib import sha256

import numpy as np
import torch
from viper import artifact
from viper.authoring import experiment, plan, replicate, stage, variant
from viper.runtime import CUDAComputeSpec
from viper.stages import StageContext, build

from bami.data.cnmf_representation import RepresentationConfig, read_expression, transform_expression
from bami.data.control_candidates import CandidateConfig, signed_feature_axis
from bami.data.control_consensus import fit_consensus
from bami.data.control_programs import _fit_nmf_restarts
from bami.pipeline import training_file
from experiments.linear_double_invariance.check import digest, encode, published

PREP = "experiments/linear_double_preparation/runs/shared/01MAAXNYN03B5C2BVT5A5ZDE3E/resolved.yaml"
INPUTS = "experiments/linear_double_invariance/runs/paired/01MAAYVSTSVEY4X95713QD8RJW/resolved.yaml"


@build(config=CandidateConfig)
def paired_fit(context: StageContext[CandidateConfig]) -> None:
    """Replay the two authenticated matrices with identical random draws."""
    cfg = context.config
    counts, libs, cells, genes = read_expression(context, "train")
    linear = RepresentationConfig(library_normalize=True, log1p=False, variance_scale=True)
    z, sd = transform_expression(counts, libs, linear)
    evidence = json.loads(context.input_file("comparison").read_text())
    with context.input_file("terms").open() as stream, np.load(stream) as terms:
        if not np.array_equal(cells, terms["cell_ids"]) or not np.array_equal(genes, terms["gene_ids"]):
            raise ValueError("Training axes changed")
        arms = (
            ("regression", terms["coefficients"][0], evidence["baseline"]),
            ("mean", terms["exact_to_32"], evidence["arms"]["exact_to_32"]["encoded"]),
        )

    for name, intercept, expected in arms:
        values = encode(z - torch.from_numpy(intercept).to(z.device))
        if digest(values) != expected:
            raise ValueError(f"Encoded matrix changed for {name}")
        # The production fitter draws W and H from this reset CUDA generator.
        torch.manual_seed(cfg.seed)
        rng = sha256(torch.cuda.get_rng_state(values.device).cpu().numpy().tobytes())
        programs, _, rmse, steps = _fit_nmf_restarts(values, cfg)
        raw = programs.cpu().numpy()
        norms = np.linalg.norm(raw, axis=2, keepdims=True)
        if np.any(norms <= 0) or not np.isfinite(norms).all():
            raise ValueError("Invalid program norm")
        with context.outputs[name].open("wb") as stream:
            np.savez(
                stream, treatment=cfg.treatment, seed=cfg.seed, initial_rng_sha256=rng.hexdigest(),
                gene_ids=genes, cell_ids=cells, feature_ids=signed_feature_axis(genes),
                programs=np.ascontiguousarray(raw / norms, dtype=np.float32),
                unnormalized_programs=raw, program_norms=norms, restart_rmse=rmse.cpu().numpy(),
                iterations=steps, intercept=intercept, training_sd=sd.cpu().numpy(),
                encoded_sha256=expected,
            )
        print(name, steps, rmse.tolist(), flush=True)


def run():
    """Let each bank select its own density survivors and winning initialization."""
    paired = stage(
        paired_fit, stage_id="paired_fit", reuse="never",
        config=CandidateConfig(treatment="linear_double", seed=9, n_restarts=12,
                               n_programs=30, max_iterations=500, program_regularization=0.0,
                               cell_weight_regularization=0.0),
        inputs=(artifact(PREP, "train", stage="prepare_cnmf_expression"),
                artifact(INPUTS, "terms", stage="compare"),
                artifact(INPUTS, "comparison", stage="compare")),
        outputs={key: training_file(key + ".npz") for key in ("regression", "mean")},
    )
    banks = tuple(
        stage(fit_consensus, stage_id="consensus_" + key, reuse="never",
              inputs={"candidates": paired.outputs[key]},
              outputs={"consensus": training_file("consensus.npz")})
        for key in ("regression", "mean")
    )
    study = experiment(
        experiment_id="linear_double_programs",
        variants=(variant("paired", stages=(paired, *banks), estimator=banks[1].outputs["consensus"]),),
        replicates=(replicate(seed=9),),
    )
    return published(plan(experiment=study, framework="torch", reproducibility="reproducible",
                          compute=CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1)))
