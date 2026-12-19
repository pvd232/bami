"""Check partition and embedding invariants on synthetic arrays."""

import numpy as np
from numpy.testing import assert_allclose
from pytest import MonkeyPatch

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
    residual = audit["max_eigen_residual"]
    assert isinstance(residual, float) and residual <= 1e-6


def test_ae_restores_finite_checkpoint_on_tiny_fixture(
    monkeypatch: MonkeyPatch,
) -> None:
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
    test_mse = audit["test_mse"]
    best_epoch = audit["best_epoch"]
    assert isinstance(test_mse, float) and np.isfinite(test_mse)
    assert isinstance(best_epoch, int) and 1 <= best_epoch <= 2
    assert len(arrays["test_indices"]) == 8


def test_ica_finite():
    from bami.data.dixit_nonlinear_embeddings import _fit_ica

    rng = np.random.default_rng(9)
    x = rng.laplace(size=(120, 5)) @ rng.normal(size=(5, 8))
    views, _, arrays = _fit_ica(x, rank=5, seed=9)
    assert views["unit_variance"].shape == (120, 5)
    assert np.isfinite(views["unit_variance"]).all()
    assert arrays["ica_components"].shape == (5, 8)


def test_neural_models_cuda(monkeypatch: MonkeyPatch) -> None:
    """Check the actual CUDA paths, best-weight restoration and split."""
    import pytest
    import torch

    from bami.data import dixit_nonlinear_embeddings as module

    if not torch.cuda.is_available():
        pytest.skip("CUDA worker required")
    monkeypatch.setattr(module, "MAX_EPOCHS", 2)
    monkeypatch.setattr(module, "PATIENCE", 2)
    rng = np.random.default_rng(9)
    counts = rng.poisson(2, size=(32, 160)).astype(np.float32)
    totals = counts.sum(axis=0) + 10
    cells = np.asarray([f"cell{i}" for i in range(160)])
    genes = np.asarray([f"gene{i}" for i in range(32)])
    ae, ae_audit, _ = module._fit_ae(
        counts, totals, np.arange(len(counts)), rank=5, seed=9, device="cuda"
    )
    assert ae["raw"].shape == (160, 5)
    assert ae_audit["best_epoch"] in (1, 2)
    views, audit, arrays = module._fit_scvi(
        counts, totals, cells, genes, rank=5, seed=9, device="cuda"
    )
    assert views["posterior_mean"].shape == (160, 5)
    assert np.isfinite(views["posterior_mean"]).all()
    assert audit["best_epoch"] in (1, 2)
    assert len(arrays["test_indices"]) == 16
