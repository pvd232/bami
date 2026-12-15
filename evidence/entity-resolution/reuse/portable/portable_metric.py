"""Experimental correctly rounded cosine. Lean checks every distinct proposal."""

import math
from decimal import Context, Decimal
from functools import lru_cache

import numpy as np
from viper.diagnostics import ZeroNorm
from viper.metrics import metric

from bami.programs import GeneProgram


@lru_cache(maxsize=32)
def _vector(snapshot: bytes) -> tuple[list[int], int]:
    coordinates = []
    for value in np.frombuffer(snapshot, dtype="<f4"):
        n, d = float(value).as_integer_ratio()
        coordinates.append(n * ((1 << 149) // d))
    return coordinates, math.sumprod(coordinates, coordinates)


@lru_cache(maxsize=256)
def _propose(a: bytes, b: bytes) -> float:
    x, xx = _vector(a)
    y, yy = _vector(b)
    if xx == 0 or yy == 0:
        raise ZeroNorm
    # A decimal approximation is only a proposal. Lean checks the exact interval.
    ctx = Context(prec=100)
    return float(ctx.divide(Decimal(math.sumprod(x, y)), ctx.sqrt(Decimal(xx * yy))))


@metric(metric_id="portable_cosine", mode="stateless", joint="distinct_keys")
def cosine_similarity(left: GeneProgram, right: GeneProgram) -> float:
    """Use the original entry objects and preserve the sign of the score."""
    if left.gene_ids is not right.gene_ids and left.gene_ids != right.gene_ids:
        raise ValueError("unaligned gene axis")
    return _propose(left.weight_bytes, right.weight_bytes)
