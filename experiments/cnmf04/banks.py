"""Fit just the two count models on the same training panel as Linear Double."""

import torch
from viper import artifact
from viper.authoring import experiment, plan, replicate, stage, variant
from viper.runtime import CUDAComputeSpec

from bami.data.control_candidates import CandidateConfig, fit_candidates
from bami.pipeline import training_file
from experiments.linear_double_invariance.check import published

PREP = "experiments/linear_double_preparation/runs/shared/01MAAXNYN03B5C2BVT5A5ZDE3E/resolved.yaml"
LINEAR = "experiments/linear_double_programs/runs/paired/01MAAZA3RS6VW04W77WC2Z6143/resolved.yaml"
COUNTS = ("nb10_full", "poisson_clip")


def launch(name, stages, estimator):
    """Use the same deterministic CUDA policy for the entire screen."""
    study = experiment(
        experiment_id=name,
        variants=(variant("paired", stages=tuple(stages), estimator=estimator),),
        replicates=(replicate(seed=9),),
    )
    return published(plan(experiment=study, framework="torch", reproducibility="reproducible",
                          compute=CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1)))


def run():
    train = artifact(PREP, "train", stage="prepare_cnmf_expression")
    fits = [
        stage(
            fit_candidates, stage_id=f"fit_{arm}", inputs=(train,), reuse="never",
            config=CandidateConfig(treatment=arm, seed=9, n_restarts=12, n_programs=30,
                                   max_iterations=500, program_regularization=0.0,
                                   cell_weight_regularization=0.0),
            outputs={"candidates": training_file("candidates.npz")},
        ) for arm in COUNTS
    ]
    return launch("cnmf04_count_banks", fits, fits[0].outputs["candidates"])
