"""Calibrate candidate density before consensus filtering."""

import json
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from math import ceil
from pathlib import Path

import numpy as np
from viper.config import BuildConfig, DiagnosticConfig
from viper.metrics import metric
from viper.stages import StageContext, build, diagnostic

from bami.diagnostics.candidate_density import (
    CandidateDensity,
    density_scores,
)
from bami.proofs import PopulationRate, Recovery

SOURCE_RUN = "01MA6FWJRNNB73PBVV64BGYM6B"
SOURCE_STAGE = "fit_remove_intercept_clip"

CANDIDATE_SHA256 = "ad810a0fc4ecdd2e1d8ce8efa1d4bf708662fb2b18bcd9b2714b56f15e6d9ef0"


@metric(specification=Recovery.average)
def mean_density_endpoint(
    score_sum: Fraction,
    partitions: Fraction,
) -> Fraction:
    r"""Calculate the mean of one endpoint of each density interval.

    For N candidate density intervals [l_i, u_i]:

        mean_lower = (1 / N) sum_i l_i
        mean_upper = (1 / N) sum_i u_i

    score_sum is the sum of the selected endpoints.
    partitions is N, the candidate population size.
    """
    return score_sum / partitions


@metric(specification=PopulationRate.rate)
def zero_density_share(
    kept: Fraction,
    total: Fraction,
) -> Fraction:
    r"""Calculate the fraction of candidates with exactly zero density.

    Z = |{i : rho_i = 0}|

    zero_density_share = Z / N

    kept is Z and total is N.
    """
    return kept / total


def quantile_bounds(
    rows: tuple[CandidateDensity, ...],
    q: Fraction,
) -> tuple[Fraction, Fraction]:
    r"""Enclose the nearest-rank density quantile.

    For N density intervals and q in (0, 1]:

        m = ceil(q * N)

        lower = l_(m)
        upper = u_(m)

    Parenthesized indices denote ascending order statistics.
    """
    if not rows or not 0 < q <= 1:
        raise ValueError("Invalid quantile population")

    index = ceil(q * len(rows)) - 1

    lower = sorted(row.density.lower for row in rows)
    upper = sorted(row.density.upper for row in rows)

    return lower[index], upper[index]


def measure_density(
    context: StageContext[BuildConfig] | StageContext[DiagnosticConfig],
) -> None:
    """Measure candidate densities before selecting a filtering threshold."""

    # 1. Authenticate the original candidate bank.
    with context.input_file("candidates").open() as stream:
        payload = stream.read()
    digest = sha256(payload).hexdigest()

    if digest != CANDIDATE_SHA256:
        raise ValueError("Candidate bank identity differs")

    with np.load(BytesIO(payload), allow_pickle=False) as archive:
        programs = archive["programs"]
        gene_ids = archive["gene_ids"]

    R, K, p = programs.shape

    if (R, K, p) != (12, 30, 2000):
        raise ValueError("Unexpected candidate dimensions")

    if gene_ids.shape != (p,):
        raise ValueError("Invalid gene axis")

    if len(np.unique(gene_ids)) != p:
        raise ValueError("Duplicate gene identities")

    # 2. Compute independently verified candidate densities.
    N = R * K
    L = max(1, 3 * R // 10)

    print(
        f"Computing densities for {N} candidates with {L} neighbors each on CUDA.",
        flush=True,
    )

    verifier = (
        Path(__file__).resolve().parents[3]
        / "lean" / ".lake" / "build" / "bin" / "candidateDensity"
    )
    with verifier.open("rb") as executable:
        verifier_hash = sha256()
        while chunk := executable.read(1024 * 1024):
            verifier_hash.update(chunk)
    verifier_digest = verifier_hash.hexdigest()
    print(f"Lean checker SHA-256: {verifier_digest}", flush=True)

    rows = density_scores(
        programs,
        neighborhood_size=L,
        device="cuda",
        verifier=verifier,
    )

    print(
        f"Lean verification complete: {len(rows)}/{N} candidates.",
        flush=True,
    )

    if len(rows) != N:
        raise ValueError("Incomplete density inventory")

    print("Evaluating certified density summaries.", flush=True)

    # 3. Measure both endpoints of the population mean.
    lower = context.evaluate(
        mean_density_endpoint,
        sum((row.density.lower for row in rows), Fraction(0)),
        Fraction(N),
        require_certified=True,
    )

    upper = context.evaluate(
        mean_density_endpoint,
        sum((row.density.upper for row in rows), Fraction(0)),
        Fraction(N),
        require_certified=True,
    )

    # Exact zero density requires every neighboring distance to be zero.
    zero_count = sum(
        all(neighbor.squared_units == 0 for neighbor in row.neighbors) for row in rows
    )

    zero_share = context.evaluate(
        zero_density_share,
        Fraction(zero_count),
        Fraction(N),
        require_certified=True,
    )

    # 4. Describe the density distribution.
    quantiles: dict[str, dict[str, str]] = {}

    for percentile in (50, 75, 80, 90, 95, 100):
        lo, hi = quantile_bounds(
            rows,
            Fraction(percentile, 100),
        )

        quantiles[str(percentile)] = {
            "lower": str(lo),
            "upper": str(hi),
        }

    # 5. Preserve every candidate and its verified neighborhood.
    report = {
        "source_run": SOURCE_RUN,
        "source_stage": SOURCE_STAGE,
        "candidate_sha256": digest,
        "verifier_sha256": verifier_digest,
        "restarts": R,
        "programs_per_restart": K,
        "genes": p,
        "candidate_count": N,
        "neighborhood_size": L,
        "mean_density": {
            "lower": str(lower.exact("value")),
            "upper": str(upper.exact("value")),
        },
        "zero_density_share": str(zero_share.exact("value")),
        "quantiles": quantiles,
        "candidates": [
            {
                "candidate": row.candidate,
                "restart": row.candidate // K,
                "component": row.candidate % K,
                "lower": str(row.density.lower),
                "upper": str(row.density.upper),
                "neighbors": [
                    {
                        "candidate": neighbor.index,
                        "squared_units": str(neighbor.squared_units),
                    }
                    for neighbor in row.neighbors
                ],
            }
            for row in rows
        ],
    }

    context.outputs["density_calibration"].write_text(
        json.dumps(report, indent=2, allow_nan=False)
    )
    print("Density calibration artifact saved.", flush=True)


@diagnostic(config=DiagnosticConfig)
def calibrate_density(context: StageContext[DiagnosticConfig]) -> None:
    """Publish terminal density calibration measurements."""
    measure_density(context)


@build(config=BuildConfig)
def replay_density_calibration(context: StageContext[BuildConfig]) -> None:
    """Reproduce the published calibration bytes as a reusable build output."""
    measure_density(context)
