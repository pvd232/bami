"""Candidate density for consensus NMF."""

import json
import struct
import subprocess
from dataclasses import dataclass
from fractions import Fraction
from math import frexp, isqrt, ldexp, sumprod
from pathlib import Path
from typing import Literal, TypedDict, cast

import numpy as np
import torch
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


def candidate_pools(
    rows: NDArray[np.float32],
    neighborhood_size: int,
    device: Literal["cpu", "cuda"] = "cuda",
) -> tuple[tuple[int, ...], ...]:
    r"""Screen candidates using bounded binary64 squared distances.

    G = V V^T

    D_ij = G_ii + G_jj - 2 G_ij

    Given a uniform absolute error bound epsilon,
    retain candidates satisfying

        D_hat_ij <= t_i + 2 epsilon,

    where t_i is the L-th smallest approximate squared
    distance from candidate i, excluding i itself.
    """
    _, p = rows.shape

    x = torch.from_numpy(rows).to(
        device=device,
        dtype=torch.float64,
    )

    gram = x @ x.T
    diagonal = gram.diagonal()

    distances = (diagonal[:, None] + diagonal[None, :] - 2 * gram).cpu().numpy()

    # Conservative power-of-two error bound.
    exponent = frexp(float(np.max(rows)))[1]
    k = (p - 1).bit_length()

    epsilon = ldexp(
        1.0,
        2 * k + 2 * exponent - 46,
    )

    if not np.isfinite(distances).all():
        raise ArithmeticError("Nonfinite approximate distances")

    np.fill_diagonal(distances, np.inf)

    threshold = np.partition(
        distances,
        neighborhood_size - 1,
        axis=1,
    )[:, neighborhood_size - 1]

    # Round the screening boundary outward.
    upper = np.nextafter(
        threshold + 2 * epsilon,
        np.inf,
    )

    return tuple(
        tuple(int(j) for j in np.flatnonzero(row))
        for row in distances <= upper[:, None]
    )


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


def screened_density_scores(
    programs: NDArray[np.float32],
    neighborhood_size: int,
) -> tuple[CandidateDensity, ...]:
    r"""Compute density by numeric screening without independent Lean replay.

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

    pools = candidate_pools(rows, neighborhood_size)

    cache: dict[tuple[int, int], int] = {}

    result: list[CandidateDensity] = []

    for i, pool in enumerate(pools):
        neighbors: list[Neighbor] = []

        for j in pool:
            a, b = min(i, j), max(i, j)
            key = (a, b)

            if key not in cache:
                cache[key] = int(
                    squared_norms[a]
                    + squared_norms[b]
                    - 2
                    * sumprod(
                        coordinates[a],
                        coordinates[b],
                    )
                )

            neighbors.append(
                Neighbor(
                    index=j,
                    squared_units=cache[key],
                )
            )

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


class _NeighborRecord(TypedDict):
    index: int
    squared_units: str


class _DensityRecord(TypedDict):
    candidate: int
    neighbors: list[_NeighborRecord]
    lower: str
    upper: str


def density_scores(
    programs: NDArray[np.float32],
    neighborhood_size: int,
    *,
    device: Literal["cpu", "cuda"] | None = None,
    verifier: Path | None = None,
    screening: Literal["dot", "coordinate"] = "dot",
    transport: Literal["binary", "json"] = "binary",
) -> tuple[CandidateDensity, ...]:
    r"""Compute candidate densities with independent exact Lean screening.

    q_ij = sum_b (u_ib - u_jb)^2

    rho_i = (1 / L) sum_{j in N_L(i)} sqrt(q_ij / 2^298).

    The hardware proposes L witness identities. Lean recomputes their
    exact distances, independently checks every omitted candidate using
    a conservative integer lower bound, and recomputes ambiguous pairs.
    Its returned neighbor order and inclusive rational density bounds
    are authoritative; hardware distances are hints only.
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
    if np.any(~np.any(rows > 0, axis=1)):
        raise ValueError("Zero candidate program")

    selected_device = device
    if selected_device is None:
        selected_device = "cuda" if torch.cuda.is_available() else "cpu"

    x = torch.from_numpy(rows).to(
        device=selected_device,
        dtype=torch.float64,
    )
    gram = x @ x.T
    diagonal = gram.diagonal()
    distances = diagonal[:, None] + diagonal[None, :] - 2 * gram
    distances.fill_diagonal_(float("inf"))
    hints = (
        distances.topk(neighborhood_size, dim=1, largest=False)
        .indices.cpu()
        .numpy()
        .astype("<u4", copy=False)
    )

    executable = verifier
    if executable is None:
        executable = (
            Path(__file__).resolve().parents[3]
            / "lean"
            / ".lake"
            / "build"
            / "bin"
            / "candidateDensity"
        )

    command = [str(executable)]
    if screening == "coordinate":
        command.append("--coordinate")
    elif screening != "dot":
        raise ValueError("Unknown screening implementation")

    if transport == "binary":
        command.append("--binary")
        packet = (
            struct.pack("<III", n, p, neighborhood_size)
            + rows.tobytes(order="C")
            + hints.tobytes(order="C")
        )
    elif transport == "json":
        packet = json.dumps(
            [rows.view("<u4").tolist(), neighborhood_size, hints.tolist()],
            separators=(",", ":"),
        ).encode()
    else:
        raise ValueError("Unknown density input transport")

    replay = subprocess.run(
        command,
        input=packet,
        capture_output=True,
        check=True,
    )
    records = cast(list[_DensityRecord], json.loads(replay.stdout))

    if len(records) != n:
        raise ValueError("Unexpected Lean density inventory")

    result: list[CandidateDensity] = []
    for i, record in enumerate(records):
        neighbors = tuple(
            Neighbor(neighbor["index"], int(neighbor["squared_units"]))
            for neighbor in record["neighbors"]
        )
        if record["candidate"] != i or len(neighbors) != neighborhood_size:
            raise ValueError("Unexpected Lean density row")
        result.append(
            CandidateDensity(
                candidate=i,
                neighbors=neighbors,
                density=Interval(
                    lower=Fraction(record["lower"]),
                    upper=Fraction(record["upper"]),
                ),
            )
        )

    return tuple(result)
