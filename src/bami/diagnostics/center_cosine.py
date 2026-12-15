"""Compare two retained centers in their original ordered gene coordinates."""

from functools import lru_cache

import numpy as np
from numpy.typing import NDArray
from viper.diagnostics import ZeroNorm
from viper.metrics import metric

from bami.programs import GeneProgram


@lru_cache(maxsize=256)
def _prepare(snapshot: bytes) -> tuple[NDArray[np.float64], float]:
    """Reuse only deterministic arithmetic on the immutable binary32 sequence."""
    vector = np.frombuffer(snapshot, dtype="<f4").astype(np.float64)
    vector.flags.writeable = False
    return vector, float(np.linalg.norm(vector))


@metric(metric_id="cosine_similarity", mode="stateless", joint="distinct_keys")
def cosine_similarity(left: GeneProgram, right: GeneProgram) -> float:
    """Score two aligned centers, preserving the scalar dot and division order."""
    if left.gene_ids is not right.gene_ids and left.gene_ids != right.gene_ids:
        raise ValueError("unaligned gene axis")
    x, a = _prepare(left.weight_bytes)
    y, b = _prepare(right.weight_bytes)
    if a == 0 or b == 0:
        raise ZeroNorm
    return float(np.dot(x, y) / (a * b))
