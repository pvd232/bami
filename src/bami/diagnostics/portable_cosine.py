"""Propose a binary64 cosine for VIPER's exact rounding check."""

import math
import struct
from functools import lru_cache

from viper.diagnostics import ZeroNorm
from viper.metrics import metric

from bami.programs import GeneProgram


def _dot(x: tuple[int, ...], y: tuple[int, ...]) -> int:
    """Require exact integer accumulation even when the runtime changes."""
    result = math.sumprod(x, y)
    if type(result) is not int:
        raise ArithmeticError("Expected an integer inner product")
    return result


@lru_cache(maxsize=32)
def _vector(snapshot: bytes) -> tuple[tuple[int, ...], int]:
    """Express each finite binary32 weight in units of 2⁻¹⁴⁹."""
    coordinates: list[int] = []
    # Match Lean's units32 even if the host flushes floating subnormals.
    for (word,) in struct.iter_unpack("<I", snapshot):
        exponent = (word >> 23) & 255
        fraction = word & 0x7FFFFF
        magnitude = ((1 << 23) | fraction) << (exponent - 1) if exponent else fraction
        coordinates.append(-magnitude if word >> 31 else magnitude)
    values = tuple(coordinates)
    return values, _dot(values, values)


@lru_cache(maxsize=256)
def _propose(a: bytes, b: bytes) -> float:
    """Compute the magnitude with integer operations and one nearest-even rounding."""
    x, xx = _vector(a)
    y, yy = _vector(b)
    if xx == 0 or yy == 0:
        raise ZeroNorm
    # In units of the smallest binary64 subnormal the squared magnitude is
    # scaled / denominator. Locate the lower neighbor before rounding.
    dot = _dot(x, y)
    denominator = xx * yy
    scaled = (dot * dot) << 2148
    floor = math.isqrt(scaled // denominator)
    shift = max(0, floor.bit_length() - 53)
    significand = floor >> shift
    halfway = (2 * significand + 1) << shift
    delta = 4 * scaled - denominator * halfway**2
    up = delta > 0 or (delta == 0 and significand % 2 == 1)
    # The hidden leading bit supplies the remaining exponent unit for normals.
    magnitude = (shift << 52) + significand + int(up)
    word = (int(dot < 0) << 63) | magnitude
    return struct.unpack(">d", word.to_bytes(8, "big"))[0]


@metric(metric_id="portable_cosine", mode="stateless", joint="distinct_keys")
def portable_cosine(left: GeneProgram, right: GeneProgram) -> float:
    """Use the ordered immutable weights of the two verified centers."""
    if left.gene_ids is not right.gene_ids and left.gene_ids != right.gene_ids:
        raise ValueError("unaligned gene axis")
    return _propose(left.weight_bytes, right.weight_bytes)
