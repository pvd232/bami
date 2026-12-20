"""Compare BAMI GPU solutions against independent binary64 reference solves.

    python scripts/solvers/check_solver_banks.py development.npz candidates.npz consensus.npz --iterations 256

Pass the frozen development NPZ, candidate NPZ and matching consensus NPZ.
Run once per arm. Uses only development controls, with parameters frozen at fit.
"""

import json
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

import numpy as np
import torch
from scipy.optimize import nnls

from bami.solvers.nnls import prepare_dense_nnls, solve_dense_nnls_tensor
from bami.solvers.ridge import encode_ridge, prepare_ridge_encoder


def inputs(
    dev: Path, candidate: Path, consensus: Path
) -> tuple[str, torch.Tensor, np.ndarray]:
    """Replay the fitting coordinates and return the covered primary decoder."""
    if (
        sha256(dev.read_bytes()).hexdigest()
        != "9b3e35555b0ca93e46c9fdf65b71c75012197346d07f8730c469d277fa7473c7"
    ):
        raise ValueError("Unexpected development split")
    with np.load(dev) as data, np.load(candidate) as fit, np.load(consensus) as bank:
        if (
            sha256(candidate.read_bytes()).hexdigest()
            != bank["candidate_sha256"].item()
        ):
            raise ValueError("Candidate and consensus differ")
        genes = data["gene_ids"]
        for archive in (fit, bank):
            np.testing.assert_array_equal(archive["gene_ids"], genes)
        if np.intersect1d(data["cell_ids"], fit["cell_ids"]).size:
            raise ValueError("Overlapping development and training cells")
        name = str(fit["treatment"].item())
        c = torch.from_numpy(data["counts"]).cuda().float()
        l = torch.from_numpy(data["library_sizes"]).cuda().double()[:, None]
        if name == "poisson_clip":
            mu = l * torch.from_numpy(fit["poisson_rates"]).cuda()
            x = ((c - mu) / mu.sqrt()).float().clamp_min(0)
        else:
            axis = np.concatenate(
                [
                    np.char.add(prefix, genes.astype(str))
                    for prefix in ("positive:", "negative:")
                ]
            )
            for archive in (fit, bank):
                np.testing.assert_array_equal(archive["feature_ids"], axis)
            if name == "linear_double":
                r = (
                    c
                    * (10000 / l).float()
                    / torch.from_numpy(fit["training_sd"]).cuda().float()
                    - torch.from_numpy(fit["intercept"]).cuda()
                )
            elif name == "nb10_full":
                mu = l * torch.from_numpy(fit["rates"]).cuda()
                r = ((c - mu) / (mu + mu.square() / 10).sqrt()).float()
            else:
                raise ValueError(name)
            x = torch.cat(
                [
                    r.clamp_min(0),
                    (-r).clamp_min(0) * (2 if name == "linear_double" else 1),
                ],
                dim=1,
            )
        covered = bank["primary_counts"] >= 9
        decoder = bank["primary_centers"][covered].T.copy()
        return name, x, decoder


def main() -> None:
    """Recheck KKT and coefficient errors independently on every development cell."""
    p = ArgumentParser(description=__doc__)
    for key in ("dev", "candidate", "consensus"):
        p.add_argument(key, type=Path)
    p.add_argument("--iterations", type=int, default=1500)
    args = p.parse_args()
    name, x, b = inputs(args.dev, args.candidate, args.consensus)
    kernel = prepare_dense_nnls(b, device="cuda")
    result = solve_dense_nnls_tensor(
        x, kernel, max_iterations=args.iterations, tolerance=1e-5
    )
    h = result.coefficients.cpu().numpy().astype(float)
    d = b.astype(float)
    y = x.cpu().numpy().astype(float)
    ref = np.stack([nnls(d, row)[0] for row in y])
    residual = h @ d.T - y
    grad = residual @ d
    err = np.abs(np.where(h > 0, grad, np.minimum(grad, 0))).max(axis=1)
    np.testing.assert_allclose(
        result.maximum_kkt_violation.item(), err.max(), atol=1e-10
    )
    np.testing.assert_allclose(
        result.reconstruction_rmse.cpu().numpy(),
        np.sqrt(np.mean(residual**2, axis=1)),
        rtol=2e-6,
    )
    ridge = prepare_ridge_encoder(b, ridge=1e-3, device="cuda")
    encoded = encode_ridge(y, ridge)
    reference = np.linalg.solve(d.T @ d + 1e-3 * np.eye(d.shape[1]), d.T @ y.T).T
    print(
        json.dumps(
            {
                "arm": name,
                "cells": len(y),
                "iterations": args.iterations,
                "features": len(d),
                "programs": d.shape[1],
                "max_update": result.maximum_update.item(),
                "max_kkt": err.max(),
                "failed_rows": int((err > 1e-5).sum()),
                "converged": bool(result.converged.item()),
                "nnls_max_abs": float(np.max(np.abs(h - ref))),
                "ridge_max_abs": float(np.max(np.abs(encoded - reference))),
                "consensus_sha256": sha256(args.consensus.read_bytes()).hexdigest(),
            }
        )
    )
    np.testing.assert_allclose(encoded, reference, rtol=1e-4, atol=1e-4)
    np.testing.assert_allclose(h, ref, rtol=1e-4, atol=1e-4)
    if not result.converged.item() or err.max() > 1e-5:
        raise ValueError("Stored coefficients failed the NNLS tolerance")


if __name__ == "__main__":
    main()
