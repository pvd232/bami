"""Measure changes in paired candidates and one-to-one matched control programs.

Run python -c 'from experiments.linear_double_programs.compare import run; run()'
after the paired fit. The run path selects both candidate sets and both banks.
"""

import json
from hashlib import sha256
from io import BytesIO

import numpy as np
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score
from viper import artifact
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.diagnostics.checked_cosine import _propose
from bami.diagnostics.population_rate import population_rate
from bami.pipeline import training_file
from experiments.linear_double_invariance.check import published

FIT = "experiments/linear_double_programs/runs/paired/01MAAZA3RS6VW04W77WC2Z6143/resolved.yaml"


def read_pair(context, name):
    """Authenticate the candidate file against the consensus that consumed it."""
    raw = context.input_file(name).read_bytes()
    with np.load(BytesIO(raw)) as data:
        fit = dict(data)
    with context.input_file(name + "_bank").open() as stream, np.load(stream) as data:
        bank = dict(data)
    if bank["candidate_sha256"].item() != sha256(raw).hexdigest():
        raise ValueError("Wrong candidate bank")
    for key in ("feature_ids", "gene_ids", "seed"):
        if not np.array_equal(fit[key], bank[key]):
            raise ValueError(key)
    return fit, bank


def similarity(x, y):
    """Use integer inner products and nearest-even binary64 rounding."""
    return _propose(x.tobytes(), y.tobytes())


def distance(x, y):
    return float(np.linalg.norm(x.astype(float) - y) / np.linalg.norm(x.astype(float)))


def top(row):
    return set(np.argsort(-row, kind="stable")[:20].tolist())


@build(config=BuildConfig)
def compare(context: StageContext[BuildConfig]) -> None:
    """Separate numerical drift from density, clustering and retention decisions."""
    a, left = read_pair(context, "regression")
    b, right = read_pair(context, "mean")
    for key in ("cell_ids", "feature_ids", "gene_ids", "training_sd", "initial_rng_sha256", "seed"):
        if not np.array_equal(a[key], b[key]):
            raise ValueError(f"Unpaired fits for {key}")
    for key in ("density_checker_sha256", "kmeans_checker_sha256"):
        if not np.array_equal(left[key], right[key]):
            raise ValueError(key)

    # Draw order identifies candidates across arms even when cluster labels change.
    x, y = a["programs"], b["programs"]
    scores = [similarity(p, q) for p, q in zip(x.reshape(360, -1), y.reshape(360, -1), strict=True)]
    l, r = (bank["primary_labels"].ravel() for bank in (left, right))
    both = (l >= 0) & (r >= 0)
    if not both.any():
        raise ValueError("No common density survivors")
    retained_l, retained_r = left["retained_cluster_ids"], right["retained_cluster_ids"]
    in_l, in_r = np.isin(l, retained_l), np.isin(r, retained_r)
    union, common = int((in_l | in_r).sum()), int((in_l & in_r).sum())
    overlap = context.evaluate(population_rate, common, union, require_certified=True)

    # Maximize total cosine over a rectangular assignment. Report unmatched rows.
    u, v = left["programs"], right["programs"]
    cos = np.array([[similarity(p, q) for q in v] for p in u])
    rows, cols = linear_sum_assignment(cos, maximize=True)
    pairs = []
    for i, j in zip(rows, cols, strict=True):
        lo, hi = int(retained_l[i]), int(retained_r[j])
        members_l, members_r = l == lo, r == hi
        pairs.append(dict(
            regression=lo, mean=hi, cosine=float(cos[i, j]), relative_l2=distance(u[i], v[j]),
            support=[int(left["primary_counts"][lo]), int(right["primary_counts"][hi])],
            shared_top20=len(top(u[i]) & top(v[j])),
            common_candidates=int((members_l & members_r).sum()),
            union_candidates=int((members_l | members_r).sum()),
            changed_members=int((members_l ^ members_r).sum()),
            mutual_best=bool(cos[i].argmax() == j and cos[:, j].argmax() == i),
        ))
    report = dict(
        inputs=[m["encoded_sha256"].item() for m in (a, b)],
        rng=a["initial_rng_sha256"].item(),
        steps=[int(m["iterations"]) for m in (a, b)],
        rmse=[m["restart_rmse"].astype(float).ravel().tolist() for m in (a, b)],
        candidate_cosines=scores, candidates_relative_l2=distance(x, y),
        density_kept=[int((m >= 0).sum()) for m in (l, r)],
        density_flips=np.flatnonzero((l >= 0) ^ (r >= 0)).tolist(),
        identical_starts=int(np.all(left["primary_starts"] == right["primary_starts"], axis=1).sum()),
        winners=[int(np.argmin([int(s) for s in m["primary_inertias"]])) for m in (left, right)],
        adjusted_rand=float(adjusted_rand_score(l[both], r[both])),
        retained=[len(u), len(v)], retained_candidate_overlap=[common, union],
        overlap_metric=overlap.ref.digest,
        unmatched_regression=np.delete(retained_l, rows).tolist(),
        unmatched_mean=np.delete(retained_r, cols).tolist(),
        matched_relative_l2=distance(u[rows], v[cols]), pairs=pairs,
    )
    context.outputs["effect"].write_text(json.dumps(report, indent=2, allow_nan=False))


def saved_inputs():
    """Give the identically named consensus outputs distinct materialization paths."""
    sources = []
    for name in ("regression", "mean"):
        sources.append(artifact(FIT, name, stage="paired_fit"))
        bank = artifact(FIT, "consensus", stage="consensus_" + name)
        sources.append(input(name + "_bank", source=bank, path="inputs/" + name + "_bank.npz"))
    return tuple(sources)


def run():
    inputs = saved_inputs()
    compare_stage = stage(compare, stage_id="compare_programs", inputs=inputs,
                          outputs={"effect": training_file("effect.json")},
                          computations=(population_rate,), reuse="never")
    study = experiment(experiment_id="linear_double_effect",
                       variants=(variant("paired", stages=(compare_stage,),
                                         estimator=compare_stage.outputs["effect"]),),
                       replicates=(replicate(seed=9),))
    return published(plan(experiment=study, framework="numpy"))
