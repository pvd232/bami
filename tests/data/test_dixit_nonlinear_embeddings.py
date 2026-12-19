"""Check partition and embedding invariants on synthetic arrays."""

import numpy as np
from numpy.testing import assert_allclose

from bami.data.dixit_nonlinear_embeddings import (
    _fit_diffusion,
    _whiten,
    split_cells,
)


def test_split_is_disjoint_exhaustive_and_repeatable():
    n = 5409
    a = split_cells(n)
    b = split_cells(n)
    assert tuple(map(len, a)) == (4327, 540, 542)
    assert np.array_equal(np.sort(np.concatenate(a)), np.arange(n))
    for first, second in zip(a, b, strict=True):
        assert np.array_equal(first, second)


def test_whitening_preserves_distances_under_invertible_linear_map():
    rng = np.random.default_rng(9)
    x = rng.normal(size=(120, 5))
    transform = rng.normal(size=(5, 5)) + 5 * np.eye(5)
    u = _whiten(x)
    v = _whiten(x @ transform + 3)
    # Centered whitened representations have the same projection matrix;
    # hence their row-wise Euclidean distances have the same squares.
    assert_allclose(u @ u.T, v @ v.T, atol=1e-12, rtol=1e-12)


def test_diffusion_map_finite_and_eigensystem_checked():
    x = np.random.default_rng(9).normal(size=(100, 8))
    views, audit, _ = _fit_diffusion(x, rank=5, seed=9)
    assert views["diffusion_time_1"].shape == (100, 5)
    assert np.isfinite(views["diffusion_time_1"]).all()
    assert audit["max_eigen_residual"] <= 1e-6


def test_ae_restores_finite_checkpoint_on_tiny_fixture(monkeypatch):
    """Exercise the fit loop without starting a real data or Viper run."""
    from bami.data import dixit_nonlinear_embeddings as module

    monkeypatch.setattr(module, "MAX_EPOCHS", 2)
    monkeypatch.setattr(module, "PATIENCE", 2)
    rng = np.random.default_rng(9)
    counts = rng.poisson(2, size=(32, 80)).astype(np.float32)
    totals = counts.sum(axis=0) + 1
    views, audit, arrays = module._fit_ae(
        counts, totals, np.arange(len(counts)), rank=5, seed=9, device="cpu"
    )
    assert views["raw"].shape == (80, 5)
    assert np.isfinite(views["raw"]).all()
    assert np.isfinite(audit["test_mse"])
    assert 1 <= audit["best_epoch"] <= 2
    assert len(arrays["test_indices"]) == 8
