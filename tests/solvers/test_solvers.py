"""Exercise the solver contracts on independent examples and both device paths."""

import numpy as np
import pytest
import torch
from scipy.optimize import nnls

from bami.solvers.nnls import (
    prepare_dense_nnls,
    solve_dense_nnls,
    solve_dense_nnls_tensor,
)
from bami.solvers.randomized_svd import randomized_right_singular_vectors
from bami.solvers.ridge import decode_ridge, encode_ridge, prepare_ridge_encoder


@pytest.fixture(
    params=[
        "cpu",
        pytest.param(
            "cuda",
            marks=pytest.mark.skipif(
                not torch.cuda.is_available(), reason="requires CUDA"
            ),
        ),
    ]
)
def device(request: pytest.FixtureRequest) -> str:
    return str(request.param)


def test_boundary_and_signed_target(device: str) -> None:
    """Zero, negative-gradient and positive-coordinate cases share one batch."""
    b = np.array([[1, 0], [1, 1], [0, 1]], dtype=np.float32)
    y = np.array([[1, 2, 3], [0, 0, 0], [-1, -2, 4]], dtype=np.float32)
    kernel = prepare_dense_nnls(b, device=device)
    expected = np.stack([nnls(b.astype(float), row.astype(float))[0] for row in y])
    residual = expected @ b.T - y
    b.fill(0)
    result = solve_dense_nnls(y, kernel, max_iterations=128, tolerance=1e-5)
    assert result.converged
    np.testing.assert_allclose(result.coefficients, expected, atol=1e-6)
    np.testing.assert_allclose(
        result.reconstruction_rmse, np.sqrt((residual**2).mean(1)), atol=1e-6
    )


def test_stagnation_is_not_convergence(device: str) -> None:
    """A tiny step can hide a large gradient on a badly scaled column."""
    k = prepare_dense_nnls(np.diag([1e4, 0.5]), device=device)
    r = solve_dense_nnls(np.array([[0, 1]]), k, max_iterations=2, tolerance=1e-5)
    assert r.maximum_update < 1e-5 < r.maximum_kkt_violation
    assert not r.converged


def test_repeated_columns(device: str) -> None:
    """A unique fit can have multiple valid coefficient vectors."""
    k = prepare_dense_nnls(np.ones((1, 2)), device=device)
    r = solve_dense_nnls(np.ones((1, 1)), k, max_iterations=8, tolerance=1e-6)
    assert r.converged
    assert r.coefficients.sum() == pytest.approx(1)


def test_tensor_rejects_nonfinite_and_empty(device: str) -> None:
    k = prepare_dense_nnls(np.eye(2), device=device)
    for x in (
        torch.empty(0, 2, device=device),
        torch.full((1, 2), torch.nan, device=device),
    ):
        with pytest.raises(ValueError):
            solve_dense_nnls_tensor(x, k, max_iterations=2, tolerance=1e-5)


@pytest.mark.parametrize("value", [np.nan, np.inf, 0.0, -1.0])
def test_invalid_thresholds(value: float) -> None:
    with pytest.raises(ValueError):
        prepare_ridge_encoder(np.eye(2), ridge=value, device="cpu")
    with pytest.raises(ValueError):
        solve_dense_nnls(
            np.eye(2),
            prepare_dense_nnls(np.eye(2), device="cpu"),
            max_iterations=2,
            tolerance=value,
        )


def test_ridge_duplicate_columns(device: str) -> None:
    """Compare to an augmented least-squares problem with signed targets."""
    b = np.array([[1, 1], [2, 2], [3, 3]], dtype=np.float32)
    y = np.array([[1, -3, 0], [0, 2, 1]], dtype=np.float32)
    p = 1e-7
    enc = prepare_ridge_encoder(b, device=device, ridge=p)
    h = encode_ridge(y, enc)
    ref = np.linalg.lstsq(
        np.vstack([b, np.sqrt(p) * np.eye(2)]),
        np.vstack([y.T, np.zeros((2, 2))]),
        rcond=None,
    )[0].T
    np.testing.assert_allclose(h, ref, atol=1e-6)
    np.testing.assert_allclose(decode_ridge(h, b), ref @ b.T, atol=1e-6)
    assert h.min() < 0
    with pytest.raises(ValueError):
        decode_ridge(h, b * np.nan)


@pytest.mark.parametrize("batch", [7, 32])
def test_svd_subspace_and_input_traffic(device: str, batch: int) -> None:
    """Tied singular vectors may rotate. Check the projector and captured energy."""
    rng = np.random.default_rng(13)
    u = np.linalg.qr(rng.normal(size=(32, 3)))[0]
    v = np.linalg.qr(rng.normal(size=(11, 3)))[0]
    x = ((u * [4, 4, 1]) @ v.T).astype(np.float32)
    r = randomized_right_singular_vectors(
        x,
        rank=3,
        oversample=3,
        power_iterations=2,
        batch_rows=batch,
        random_seed=8,
        device=device,
    )
    q = r.right_vectors.astype(float)
    np.testing.assert_allclose(q.T @ q, np.eye(3), atol=2e-6)
    np.testing.assert_allclose(q @ q.T, v @ v.T, atol=3e-6)
    np.testing.assert_allclose(r.singular_values, [4, 4, 1], atol=5e-6)
    assert np.linalg.norm(x - (x @ q) @ q.T) < 1e-5
    passes = 1 if batch == 32 else 6
    assert r.input_transfer_count == passes * ((32 + batch - 1) // batch)
    assert r.input_transfer_bytes == passes * x.nbytes
