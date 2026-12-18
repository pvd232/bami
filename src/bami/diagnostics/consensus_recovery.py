"""Measure consensus recovery across disjoint groups of NMF restarts."""

from collections.abc import Iterator
from hashlib import sha256
from io import BytesIO
from itertools import combinations

import numpy as np
from numpy.typing import NDArray

from bami.diagnostics.restart_panel import FIT, PINS, TENSOR

type RestartGroup = tuple[int, ...]


def restart_partitions() -> Iterator[tuple[RestartGroup, RestartGroup]]:
    """Yield every unique balanced partition of the 12 archived restarts.

    Each group contains six zero-based indices into the restart axis.
    Fixing restart zero in the first group eliminates complementary
    duplicates while preserving every distinct partition.
    """
    restarts = range(12)

    for remaining in combinations(range(1, 12), 5):
        left = (0, *remaining)
        right = tuple(r for r in restarts if r not in left)

        yield left, right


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
