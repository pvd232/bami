"""Candidate density for consensus NMF."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from math import isqrt, sumprod

import numpy as np
from numpy.typing import NDArray

from bami.diagnostics.portable_reference import units
from bami.diagnostics.restart_similarity import (
    SCALE,
    Interval,
    mean,
)

UNIT_SQUARED_DENOMINATOR = 1 << 298


@dataclass(frozen=True)
class Neighbor:
    """Candidate identity and exact squared distance."""

    index: int
    squared_units: int


@dataclass(frozen=True)
class CandidateDensity:
    """Density enclosure and contributing candidate identities."""

    candidate: int
    neighbors: tuple[Neighbor, ...]
    density: Interval


def distance_bounds(
    squared_units: int,
    scale: int = SCALE,
) -> Interval:
    r"""Enclose the Euclidean distance.

    Given q >= 0, compute rational bounds on

        d = sqrt(q / 2^298).

    The enclosure has width at most 1 / scale.
    """
    if squared_units < 0 or scale <= 0:
        raise ValueError("Invalid squared distance or scale")

    a = squared_units * scale * scale
    b = UNIT_SQUARED_DENOMINATOR

    k = isqrt(a // b)

    upper = k + int(k * k * b != a)

    return Interval(
        lower=Fraction(k, scale),
        upper=Fraction(upper, scale),
    )


def density_scores(
    programs: NDArray[np.float32],
    neighborhood_size: int,
) -> tuple[CandidateDensity, ...]:
    r"""Compute the mean nearest-neighbor distance of each candidate.

    For candidate i, let N_L(i) contain the L candidates with
    the smallest squared distances from i, excluding i.

        q_ij = sum_b (u_ib - u_jb)^2

        rho_i = (1 / L) sum_{j in N_L(i)} sqrt(q_ij / 2^298)

    Resolve distance ties using ascending candidate indices.
    Preserve exact rational enclosures of all density scores.
    """
    if programs.ndim != 3:
        raise ValueError("Expected a restart × program × gene tensor")

    R, K, p = programs.shape
    n = R * K

    if R < 2 or K < 1 or p < 1:
        raise ValueError("Invalid candidate dimensions")

    if programs.dtype.str != "<f4":
        raise ValueError("Expected little-endian binary32 programs")

    if not 1 <= neighborhood_size < n:
        raise ValueError("Invalid neighborhood size")

    if not np.isfinite(programs).all() or np.any(programs < 0):
        raise ValueError("Expected finite nonnegative programs")

    rows = np.ascontiguousarray(programs).reshape(n, p)
    words = rows.view("<u4")

    coordinates: tuple[tuple[int, ...], ...] = tuple(
        tuple(units(int(word)) for word in row) for row in words
    )

    squared_norms = tuple(sumprod(row, row) for row in coordinates)

    if any(norm == 0 for norm in squared_norms):
        raise ValueError("Zero candidate program")

    distances: list[list[Neighbor]] = [[] for _ in range(n)]

    # Compute each unordered candidate pair exactly once.
    for i, j in combinations(range(n), 2):
        q = (
            squared_norms[i]
            + squared_norms[j]
            - 2 * sumprod(coordinates[i], coordinates[j])
        )
        q = int(q)
        distances[i].append(Neighbor(j, q))
        distances[j].append(Neighbor(i, q))

    result: list[CandidateDensity] = []

    for i, neighbors in enumerate(distances):
        nearest = tuple(
            sorted(
                neighbors,
                key=lambda neighbor: (
                    neighbor.squared_units,
                    neighbor.index,
                ),
            )[:neighborhood_size]
        )

        density = mean(distance_bounds(neighbor.squared_units) for neighbor in nearest)

        result.append(
            CandidateDensity(
                candidate=i,
                neighbors=nearest,
                density=density,
            )
        )

    return tuple(result)


def retain_density(
    density: Interval,
    threshold: Fraction,
) -> bool:
    r"""Determine whether a candidate satisfies rho_i < tau.

    True  when the entire enclosure lies below tau.
    False when the entire enclosure lies at or above tau.

    Raise an error when the enclosure leaves the decision
    unresolved.
    """
    if density.upper < threshold:
        return True

    if density.lower >= threshold:
        return False

    raise ArithmeticError("Unresolved density threshold comparison")
