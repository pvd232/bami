"""Hold the candidate filter fixed while changing learned program weights.

Run python -c 'from experiments.linear_double_programs.filter import run; run()'.
"""

import json
from fractions import Fraction

import numpy as np
import torch
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score
from viper.authoring import experiment, plan, replicate, stage, variant
from viper.config import BuildConfig
from viper.runtime import CUDAComputeSpec
from viper.stages import StageContext, build

from bami.data.control_consensus import THRESHOLD, cluster
from bami.diagnostics.candidate_density import CandidateDensity, retain_density
from bami.diagnostics.restart_similarity import Interval
from bami.pipeline import training_file
from experiments.linear_double_invariance.check import published
from experiments.linear_double_programs.compare import read_pair, saved_inputs, similarity


def frozen_density(bank):
    """Replay the saved Lean bounds under the original threshold rule."""
    rows = tuple(CandidateDensity(i, (), Interval(Fraction(str(a)), Fraction(str(b))))
                 for i, (a, b) in enumerate(bank["density_bounds"]))
    selected = [retain_density(row.density, THRESHOLD) for row in rows]
    if not np.array_equal(selected, bank["primary_labels"].ravel() >= 0):
        raise ValueError("Density selection differs from the saved run")
    return rows


@build(config=BuildConfig)
def exchange(context: StageContext[BuildConfig]) -> None:
    """Compare both weight tensors under each fixed candidate inventory."""
    a, left = read_pair(context, "regression")
    b, right = read_pair(context, "mean")
    for key in ("cell_ids", "feature_ids", "initial_rng_sha256", "seed"):
        if not np.array_equal(a[key], b[key]):
            raise ValueError(key)
    flips = np.flatnonzero((left["primary_labels"] < 0).ravel() != (right["primary_labels"] < 0).ravel())
    report = {"threshold": str(THRESHOLD), "flips": flips.tolist()}
    arrays = {}
    for name, bank, other in (("regression", left, b), ("mean", right, a)):
        rows = frozen_density(bank)
        fit = cluster(other["programs"], rows, int(bank["seed"]))
        valid = fit.labels >= 0
        old = bank["primary_labels"]
        if not np.array_equal(valid, old >= 0):
            raise ValueError("Filter mismatch")
        ids = np.flatnonzero(fit.counts >= 9)
        cos = np.array([[similarity(x, y) for y in fit.centers[ids]] for x in bank["programs"]])
        i, j = linear_sum_assignment(cos, maximize=True)
        report[name] = dict(
            density_bounds=[[str(rows[k].density.lower), str(rows[k].density.upper)] for k in flips],
            original_flip_labels=old.ravel()[flips].tolist(),
            original_retained_ids=bank["retained_cluster_ids"].tolist(),
            crossed_retained_ids=ids.tolist(),
            identical_starts=int(np.all(bank["primary_starts"] == fit.starts, axis=1).sum()),
            same_all_start_labels=bool(np.array_equal(bank["primary_start_labels"], fit.start_labels)),
            same_final_labels=bool(np.array_equal(old, fit.labels)),
            ari=float(adjusted_rand_score(old[valid], fit.labels[valid])),
            matched_cosines=cos[i,j].tolist(),
            winners=[int(np.argmin(list(map(int, bank["primary_inertias"])))), int(np.argmin(fit.inertias))],
        )
        for field in ("labels", "counts", "centers", "starts", "start_labels", "iterations"):
            arrays[name + "_" + field] = getattr(fit, field)
        arrays[name + "_inertias"] = [str(z) for z in fit.inertias]
    with context.outputs["assignments"].open("wb") as stream:
        np.savez(stream, **arrays)
    context.outputs["crossed"].write_text(json.dumps(report, indent=2, allow_nan=False))


def run():
    inputs = saved_inputs()
    test = stage(exchange, stage_id="exchange", inputs=inputs, reuse="never",
                 outputs={"assignments": training_file("assignments.npz"),
                          "crossed": training_file("crossed.json")})
    study = experiment(experiment_id="linear_double_filter",
                       variants=(variant("paired", stages=(test,), estimator=test.outputs["crossed"]),),
                       replicates=(replicate(seed=9),))
    return published(plan(experiment=study, framework="torch", reproducibility="reproducible",
                          compute=CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1)))
