"""Recompute in-sample control metrics from a published BAMI run."""

import csv
import json

import numpy as np
from viper.artifact_values import FileObject
from viper.artifacts import artifact

RUN = "experiments/bami_preparation/runs/baseline/01M9T4BSFRVMK5YZMV0935DDT6/resolved.yaml"


def saved(stage: str, name: str) -> FileObject:
    """Open one file from this run, using its pinned source and version."""
    item = artifact(
        RUN,
        stage,
        name,
        trusted_source_repositories=frozenset({"https://github.com/pvd232/bami"}),
    )
    if not isinstance(item, FileObject):
        raise TypeError(f"Expected a file for {stage}/{name}")
    return item


def load(stage: str, name: str):
    """Read the named NumPy archive through VIPER's verified file handle."""
    with (
        saved(stage, name).open() as stream,
        np.load(stream, allow_pickle=False) as bundle,
    ):
        return dict(bundle)


def rms(x):
    """Report one pooled RMSE across the same cells and genes."""
    return float(np.sqrt(np.mean(np.square(x, dtype=np.float64))))


fit = load("fit_control_programs", "control_programs")
controls = load("prepare_control_expression", "control_expression")
nuisance = load("prepare_control_nuisance", "control_nuisance_variables")
np.testing.assert_array_equal(fit["cell_ids"], controls["cell_ids"])
np.testing.assert_array_equal(fit["gene_ids"], controls["gene_ids"])
np.testing.assert_array_equal(fit["cell_ids"], nuisance["nuisance_cell_ids"])
x = controls["expression"].astype(np.float64)
z = np.column_stack([np.ones(len(x)), nuisance["z_ctrl_nuisance"]])
resid = x - z @ fit["regression_coefficients"]
h = fit["programs"].astype(np.float64)
w = fit["cell_program_weights"].astype(np.float64)
assert h.min() >= 0 and w.min() >= 0
estimate = w @ h - fit["gene_offsets"]
errors = resid - estimate
cells = np.sqrt(np.mean(errors**2, axis=1))
np.testing.assert_allclose(cells, fit["cell_reconstruction_rmse"], atol=1.0e-6, rtol=0)
baseline = rms(resid)
model = rms(errors)
initial = fit["restart_reconstruction_rmse"]
c = fit["cluster_assignments"]
a = fit["normalized_restart_programs"].astype(np.float64)
cover = np.array(
    [(c == i).any(axis=1).sum() for i in range(len(fit["restart_coverage"]))]
)
np.testing.assert_allclose(cover / len(c), fit["restart_coverage"])
ids = fit["retained_cluster_ids"]
np.testing.assert_array_equal(np.flatnonzero(cover / len(c) >= 0.7), ids)
report = saved("inspect_control_programs", "report")
rows = list(csv.DictReader(report.read_text().splitlines()))
assert len(rows) == len(ids)
for i, row in zip(ids, rows, strict=True):
    masks = c == i
    assert int(row["program_id"]) == i and int(row["candidate_count"]) == masks.sum()
    pairs = [
        (a[r, masks[r]] @ a[s, masks[s]].T).mean()
        for r in range(len(c))
        if masks[r].any()
        for s in range(r)
        if masks[s].any()
    ]
    np.testing.assert_allclose(np.mean(pairs), float(row["mean_cosine"]), atol=1.0e-7)
sim = h @ h.T / np.outer(np.linalg.norm(h, axis=1), np.linalg.norm(h, axis=1))
ii, jj = np.triu_indices(len(h), 1)
print(
    json.dumps(
        {
            "shape": x.shape,
            "gene_mean_rmse": rms(x - x.mean(axis=0)),
            "nuisance_only_rmse": baseline,
            "joint_restart_rmse_range": [initial.min(), initial.max()],
            "joint_restart_rmse_mean": initial.mean(),
            "pooled_rmse": model,
            "mean_cell_rmse": cells.mean(),
            "rmse_reduction": 1 - model / baseline,
            "residual_mse_reduction": 1 - (model / baseline) ** 2,
            "cells_improved": float(np.mean(cells < np.sqrt((resid**2).mean(axis=1)))),
            "max_discrepancy": float(
                np.max(abs(cells - fit["cell_reconstruction_rmse"]))
            ),
            "restarted_in_all": ids[cover[ids] == len(c)].tolist(),
            "coverage_histogram": np.bincount(cover[ids]).tolist(),
            "median_cosine": float(np.median([float(r["mean_cosine"]) for r in rows])),
            "nearest_centers": [
                (int(ids[ii[k]]), int(ids[jj[k]]), float(sim[ii[k], jj[k]]))
                for k in np.argsort(-sim[ii, jj])[:5]
            ],
            "iterations": int(fit["completed_nmf_iterations"]),
        },
        indent=2,
    )
)
