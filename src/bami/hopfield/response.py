"""Construct the response dictionary from FIT cells in one control geometry."""

from pathlib import Path
from tempfile import TemporaryDirectory

import h5py
import numpy as np
import torch
from viper.stages import StageContext, build

from bami.solvers.randomized_svd import randomized_right_singular_vectors
from bami.solvers.ridge import encode_ridge, prepare_ridge_encoder

from .project import Arm

SEED = 123457


def whiten(h, donor):
    """Estimate location and regularized covariance on QC controls only."""
    if donor.sum() < 2 or not np.isfinite(h).all():
        raise ValueError("need finite coordinates and at least two donors")
    location = h[donor].mean(0)
    centered = h - location
    c = centered[donor]
    factor = np.linalg.cholesky(c.T @ c / (len(c) - 1) + 1e-4 * np.eye(c.shape[1]))
    return np.linalg.solve(factor, centered.T).T, location, factor


def transport(query, controls):
    """Return treated-by-donor conditional weights and final log-scaling change.

    Work in the log domain to preserve small row masses. Each perturbation
    has its own uniform source distribution over its treated cells.
    """
    cost = torch.cdist(query, controls).square() / query.shape[1]
    kernel = -cost / 0.5
    v = kernel.new_zeros(len(controls))
    exponent = 1 / (1 + 0.5)
    for step in range(1, 61):
        u = exponent * (-np.log(len(query)) - torch.logsumexp(kernel + v, dim=1))
        updated = exponent * (
            -np.log(len(controls)) - torch.logsumexp(kernel + u[:, None], dim=0)
        )
        delta = (updated - v).abs().max().item()
        v = updated
        if delta <= 1e-5:
            break
    # The left scaling cancels when conditioning on the treated row.
    weights = torch.softmax(kernel + v, dim=1)
    if not torch.isfinite(weights).all():
        raise ValueError("nonfinite transport weights")
    return weights, step, delta


def dictionary(cohort, projection, out, device, rank=210):
    """Save population means, cell membership and the FIT-only low-rank basis.

    Sorted population order matches the annotation matrix. A disk-backed
    FIT matrix bounds RAM during the repeated randomized SVD passes.
    """
    np.testing.assert_array_equal(cohort["barcode"][:], projection["barcode"][:])
    codes = cohort["population"][:]
    donor = codes == 0
    nfit = int(cohort.attrs["fit"])
    z, location, factor = whiten(projection["h"][:], donor)
    out["whitening_mean"], out["whitening_factor"] = location, factor
    out["genes"], out["response_genes"] = (
        cohort["genes"][:],
        cohort["response_genes"][:],
    )
    out.attrs["fit"] = nfit
    y = cohort["response"][:]
    controls = torch.as_tensor(z[donor], device=device)
    expression = torch.as_tensor(y[donor], device=device)
    baseline = y[donor].mean(0, dtype=float)
    fit_size = int(np.count_nonzero((codes > 0) & (codes <= nfit)))
    means, global_means, diagnostics, fit_rows = [], [], [], []
    with TemporaryDirectory() as tmp:
        cells = np.memmap(
            Path(tmp) / "fit.f32", mode="w+", dtype="f4", shape=(fit_size, y.shape[1])
        )
        offset = 0
        for code in range(1, len(cohort["genes"]) + 1):
            rows = np.flatnonzero(codes == code)
            if not len(rows):
                raise ValueError("empty perturbation")
            weights, steps, delta = transport(
                torch.as_tensor(z[rows], device=device), controls
            )
            residual = y[rows] - (weights.float() @ expression).cpu().numpy()
            means.append(residual.mean(0, dtype=float))
            global_means.append(y[rows].mean(0, dtype=float) - baseline)
            diagnostics.append(
                (len(rows), steps, delta, weights.square().sum(1).mean().item())
            )
            if code <= nfit:
                cells[offset : offset + len(rows)] = residual
                fit_rows.extend(rows)
                offset += len(rows)
        if offset != fit_size:
            raise ValueError("incomplete FIT residual matrix")
        center = cells.mean(0, dtype=float)
        for start in range(0, fit_size, 2048):
            cells[start : start + 2048] -= center
        svd = randomized_right_singular_vectors(
            cells,
            rank=rank,
            oversample=16,
            power_iterations=2,
            batch_rows=2048,
            random_seed=SEED,
            device=device,
        )
        del cells
    decoder = svd.right_vectors
    encoder = prepare_ridge_encoder(decoder, ridge=1e-3, device=device)
    values = encode_ridge(np.asarray(means) - center, encoder)
    out["fit_cell_ids"] = cohort["barcode"][:][fit_rows]
    out["center"], out["decoder"], out["singular_values"] = (
        center,
        decoder,
        svd.singular_values,
    )
    out["codes"], out["matched"], out["global"] = (
        values,
        np.asarray(means),
        np.asarray(global_means),
    )
    out["reconstruction_rmse"] = np.sqrt(
        np.mean((values @ decoder.T + center - means) ** 2, axis=1)
    )
    for name, data in zip(
        ("cells", "iterations", "delta", "concentration"),
        zip(*diagnostics),
        strict=True,
    ):
        out[name] = np.asarray(data)


@build(config=Arm)
def responses(context: StageContext[Arm]) -> None:
    """Bind the projection to its exact cohort before computing residuals."""
    with (
        context.input_file("cohort").open() as a,
        h5py.File(a, "r") as cohort,
        context.input_file("projection").open() as b,
        h5py.File(b, "r") as projection,
        h5py.File(context.outputs["dictionary"], "w") as out,
    ):
        if projection.attrs["arm"] != context.config.name:
            raise ValueError("wrong projection arm")
        dictionary(cohort, projection, out, context.config.device)
