"""Publish consensus gene weights and cell weights from the winning paired fit."""

import numpy as np
import torch
from viper.stages import StageContext, build

from bami.data.control_programs import (
    ControlProgramFitConfig,
    _refit_cell_program_weights,
    _regress_control_expression,
)


def retained_centers(programs, assignments, threshold):
    """Return sorted cluster IDs, coverage, and means of the saved member vectors."""
    if programs.ndim != 3 or assignments.shape != programs.shape[:2]:
        raise ValueError("Candidate and assignment axes differ")
    restarts, clusters, genes = programs.shape
    if restarts < 2 or genes == 0 or programs.dtype != np.float32:
        raise ValueError("Expected nonempty float32 restart programs")
    if (assignments.dtype.kind not in "iu" or assignments.min() < 0
            or assignments.max() >= clusters or not np.isfinite(programs).all()
            or np.any(programs < 0)):
        raise ValueError("Invalid candidate programs or assignments")
    counts = (assignments[:, :, None] == np.arange(clusters)).any(axis=1).sum(axis=0)
    coverage = counts / restarts
    ids = np.flatnonzero(coverage >= threshold).astype(np.int32)
    if not ids.size:
        raise ValueError("No retained clusters")
    # Accumulate each saved membership in float64 and round the means to float32.
    centers = np.stack([programs[assignments == c].mean(axis=0, dtype=np.float64) for c in ids]).astype(np.float32)
    return ids, coverage.astype(np.float32), centers


@build(config=ControlProgramFitConfig)
def refit_clipped_control_programs(context: StageContext[ControlProgramFitConfig]) -> None:
    """Refit cell weights against retained centers from the archived clip arm."""
    # 1. Read the archived normalized candidates and preserve their identities.
    with context.input_file("candidates").open() as f, np.load(f, allow_pickle=False) as a:
        programs = a["programs"]
        assignments = a["assignments"]
        cell_ids, gene_ids = a["cell_ids"], a["gene_ids"]
        restart_rmse, iterations = a["restart_rmse"], a["iterations"]
    if programs.shape != (context.config.n_restarts, context.config.n_programs, len(gene_ids)):
        raise ValueError("Candidate dimensions differ from configuration")
    ids, coverage, centers = retained_centers(programs, assignments, context.config.minimum_restart_coverage)

    # 2. Reconstruct the exact preprocessing condition: remove intercept, clip.
    with context.input_file("control_expression").open() as f, np.load(f, allow_pickle=False) as a:
        if not np.array_equal(a["cell_ids"], cell_ids) or not np.array_equal(a["gene_ids"], gene_ids):
            raise ValueError("Expression identities differ from candidate fit")
        expression = torch.from_numpy(a["expression"]).to("cuda")
    with context.input_file("control_nuisance_variables").open() as f, np.load(f, allow_pickle=False) as a:
        if not np.array_equal(a["nuisance_cell_ids"], cell_ids):
            raise ValueError("Nuisance identities differ from candidate fit")
        nuisance = torch.from_numpy(a["z_ctrl_nuisance"]).to("cuda")
    residuals, coefficients = _regress_control_expression(expression, nuisance)
    values = residuals.clamp_min_(0.0)

    # 3. Fit cell usage while holding every retained gene weight fixed.
    weights, rmse = _refit_cell_program_weights(values, centers, context.config)
    if weights.shape != (len(cell_ids), len(ids)) or not torch.isfinite(weights).all().item():
        raise ValueError("Invalid cell program weights")
    np.savez(
        context.outputs["control_programs"],
        cell_ids=cell_ids, gene_ids=gene_ids, programs=centers,
        cell_program_weights=weights.cpu().numpy(), cell_reconstruction_rmse=rmse.cpu().numpy(),
        regression_coefficients=coefficients.cpu().numpy(), gene_offsets=np.zeros(len(gene_ids), dtype=np.float32),
        normalized_restart_programs=programs, cluster_assignments=assignments,
        restart_coverage=coverage, retained_cluster_ids=ids,
        restart_reconstruction_rmse=restart_rmse, completed_nmf_iterations=iterations,
        preprocessing=np.asarray("remove_intercept_clip"),
    )
