"""Measure recurrence of the consensus programs in the archived control fit."""

import json
from fractions import Fraction
from hashlib import sha256
from io import BytesIO

import numpy as np
from viper.config import BuildConfig, DiagnosticConfig
from viper.metrics import metric
from viper.stages import StageContext, build, diagnostic

from bami.proofs import PopulationRate, RestartCoverage

# The completed fit_control_programs publication identifies this exact archive.
FIT_RUN = "01M9T4BSFRVMK5YZMV0935DDT6"
FIT_SHA256 = "04a3cd33a7e4d409ed10d66f0ad3925ede0381767a97bf8a5aea0205673b5acf"
RESTARTS = 12
CLUSTERS = 30


@metric(specification=RestartCoverage.remaining)
def retained_programs(total: Fraction, excluded: Fraction) -> Fraction:
    """Remove clusters below the prespecified restart threshold."""
    return total - excluded


@metric(
    specification=RestartCoverage.remaining,
    requires={"total": (retained_programs, "value")},
)
def complete_programs(total: Fraction, excluded: Fraction) -> Fraction:
    """Remove retained clusters missing from at least one restart."""
    return total - excluded


@metric(
    specification=PopulationRate.rate,
    requires={
        "kept": (complete_programs, "value"),
        "total": (retained_programs, "value"),
    },
)
def complete_share(kept: Fraction, total: Fraction) -> Fraction:
    """Fraction of retained programs represented in every restart."""
    return kept / total


@metric(
    specification=RestartCoverage.mean,
    requires={"programs": (retained_programs, "value")},
)
def mean_coverage(
    observed: Fraction, programs: Fraction, restarts: Fraction
) -> Fraction:
    """Fraction of all retained program and restart pairs represented."""
    return observed / (programs * restarts)


def restart_counts(assignments: np.ndarray, clusters: int) -> np.ndarray:
    """Each row is a restart. Repeated cluster labels in a row contribute once."""
    if (
        assignments.ndim != 2
        or not assignments.size
        or assignments.dtype.kind not in "iu"
        or assignments.min() < 0
        or assignments.max() >= clusters
    ):
        raise ValueError("invalid restart assignments")
    return (assignments[:, :, None] == np.arange(clusters)).any(axis=1).sum(axis=0)


def coverage_from_fit(payload: bytes) -> list[int]:
    """Recover the pinned program order and independently check the saved coverage."""
    if sha256(payload).hexdigest() != FIT_SHA256:
        raise ValueError("control fit differs from the published archive")
    with np.load(BytesIO(payload), allow_pickle=False) as fit:
        assignments = fit["cluster_assignments"]
        if assignments.shape != (RESTARTS, CLUSTERS):
            raise ValueError("unexpected restart dimensions")
        counts = restart_counts(assignments, CLUSTERS)
        # The frozen fit uses 70% coverage. Compare integers before rounding.
        ids = np.flatnonzero(10 * counts >= 7 * RESTARTS)
        if not np.array_equal(ids, fit["retained_cluster_ids"]) or not np.array_equal(
            (counts / RESTARTS).astype(np.float32), fit["restart_coverage"]
        ):
            raise ValueError("restart membership disagrees with the fit")
        return counts[ids].tolist()


@build(config=BuildConfig)
def count_restarts(context: StageContext[BuildConfig]) -> None:
    """Reconstruct the coverage of each retained program from its assignments."""
    counts = coverage_from_fit(context.input_file("fit").read_bytes())
    retained = context.evaluate(retained_programs, CLUSTERS, CLUSTERS - len(counts))
    context.evaluate(complete_programs, retained, sum(n < RESTARTS for n in counts))
    context.outputs["counts"].write_text(json.dumps(counts))


@diagnostic(config=DiagnosticConfig)
def summarize_restarts(context: StageContext[DiagnosticConfig]) -> None:
    """Bind both fractions to the original count measurements across stages."""
    counts = json.loads(context.input_file("counts").read_bytes())
    retained = context.result("counts", retained_programs)
    complete = context.result("counts", complete_programs)
    if retained.exact("value") != len(counts) or complete.exact(
        "value"
    ) != counts.count(RESTARTS):
        raise ValueError("coverage artifact differs from the producer results")
    share = context.evaluate(complete_share, complete, retained)
    mean = context.evaluate(mean_coverage, sum(counts), retained, RESTARTS)
    context.outputs["summary"].write_text(
        json.dumps(
            {
                "fit_run": FIT_RUN,
                "fit_sha256": FIT_SHA256,
                "retained": retained.ref.digest,
                "complete": complete.ref.digest,
                "share": share.ref.digest,
                "mean": mean.ref.digest,
            },
            sort_keys=True,
        )
    )
