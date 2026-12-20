"""Prepare and apply ridge encoders for dense response coordinates."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import torch


@dataclass(frozen=True)
class RidgeEncoder:
    """Hold a device-resident decoder and its ridge projection matrix."""

    decoder: torch.Tensor
    projection: torch.Tensor


def prepare_ridge_encoder(
    decoder: np.ndarray,
    *,
    ridge: float,
    device: str,
) -> RidgeEncoder:
    """Prepare the unconstrained signed encoder for a features × rank decoder.

    Solve (DᵀD + λI) Pᵀ = Dᵀ once in double precision. A positive penalty
    can disappear when added to a large binary32 diagonal. Cache P in
    binary32 for subsequent batched row encoding.
    """

    matrix = np.asarray(decoder, dtype=np.float32, order="C")
    if matrix.ndim != 2 or 0 in matrix.shape:
        raise ValueError("ridge decoder must be two-dimensional")
    if not np.isfinite(matrix).all():
        raise ValueError("ridge decoder must be finite")
    if not np.isfinite(ridge) or ridge <= 0.0:
        raise ValueError("ridge must be positive")

    execution_device = torch.device(device)
    if execution_device.type == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but is unavailable")

    decoder_tensor = torch.tensor(
        matrix,
        dtype=torch.float32,
        device=execution_device,
    )
    d = decoder_tensor.double()
    gram = d.T @ d
    gram.diagonal().add_(ridge)
    projection = torch.linalg.solve(gram, d.T).T.float().contiguous()
    if not torch.isfinite(projection).all().item():
        raise FloatingPointError("Nonfinite ridge projection")
    return RidgeEncoder(
        decoder=decoder_tensor,
        projection=projection,
    )


def encode_ridge(
    values: np.ndarray,
    encoder: RidgeEncoder,
) -> np.ndarray:
    """Encode rows with a prepared ridge projection."""

    matrix = np.asarray(values, dtype=np.float32, order="C")
    if matrix.ndim != 2:
        raise ValueError("ridge input must be two-dimensional")
    if matrix.shape[1] != encoder.decoder.shape[0]:
        raise ValueError("ridge input and decoder axes differ")
    if not np.isfinite(matrix).all():
        raise ValueError("ridge input must be finite")

    encoded = (
        torch.as_tensor(
            matrix,
            dtype=torch.float32,
            device=encoder.decoder.device,
        )
        @ encoder.projection
    )
    if not torch.isfinite(encoded).all().item():
        raise FloatingPointError("Nonfinite ridge encoding")
    return encoded.detach().cpu().numpy().astype(np.float32, copy=False)


def decode_ridge(
    coefficients: np.ndarray,
    decoder: np.ndarray,
) -> np.ndarray:
    """Decode coefficient rows through the supplied basis."""

    encoded = np.asarray(coefficients, dtype=np.float32, order="C")
    basis = np.asarray(decoder, dtype=np.float32, order="C")
    if encoded.ndim != 2 or basis.ndim != 2:
        raise ValueError("ridge coefficients and decoder must be matrices")
    if encoded.shape[1] != basis.shape[1]:
        raise ValueError("ridge coefficient and decoder widths differ")
    if not np.isfinite(encoded).all() or not np.isfinite(basis).all():
        raise ValueError("Ridge coefficients and decoder must be finite")
    result = np.asarray(encoded @ basis.T, dtype=np.float32, order="C")
    if not np.isfinite(result).all():
        raise FloatingPointError("Nonfinite ridge reconstruction")
    return result
