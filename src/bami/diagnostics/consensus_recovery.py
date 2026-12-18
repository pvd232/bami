"""Measure consensus recovery across disjoint groups of NMF restarts."""

from hashlib import sha256
from io import BytesIO

import numpy as np
from numpy.typing import NDArray

from bami.diagnostics.restart_panel import FIT, PINS, TENSOR


def restart_candidates(payload: bytes) -> NDArray[np.float32]:
    """Recover the original normalized candidates before consensus clustering.

    The axes identify NMF restart, candidate program and gene.
    Each candidate retains its original binary32 coordinates.
    """
    if sha256(payload).hexdigest() != PINS[FIT]:
        raise ValueError("Unexpected control-program fit")

    with np.load(BytesIO(payload), allow_pickle=False) as fit:
        candidates = fit[TENSOR]

    if candidates.shape != (12, 30, 2000):
        raise ValueError("Unexpected candidate dimensions")

    if candidates.dtype.str != "<f4":
        raise ValueError("Expected little-endian binary32 candidates")

    if not np.isfinite(candidates).all():
        raise ValueError("Nonfinite candidate coordinates")

    if np.any(~candidates.any(axis=2)):
        raise ValueError("Zero-length candidate program")

    candidates.setflags(write=False)
    return candidates