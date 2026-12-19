"""Reconstruct disjoint consensus models and record their comparison in VIPER."""

import json
from fractions import Fraction
from io import BytesIO

import numpy as np
from threadpoolctl import threadpool_limits
from viper.config import BuildConfig, DiagnosticConfig
from viper.metrics import metric
from viper.stages import StageContext, build, diagnostic

from bami.data.control_programs import (
    ControlProgramFitConfig,
    cluster_normalized_programs,
)
from bami.diagnostics.consensus_matching import ANCHORS, compare, integer_rows
from bami.diagnostics.consensus_recovery import restart_candidates, restart_partitions
from bami.proofs import PopulationRate, Recovery, RestartCoverage


def reference_rows(payload):
    """Extract the original six centers for descriptive labeling after matching."""
    with np.load(BytesIO(payload), allow_pickle=False) as fit:
        ids = fit["retained_cluster_ids"].tolist()
        return list(integer_rows(fit["programs"][[ids.index(p) for p in ANCHORS]]))


def recover(payload, device="cuda"):
    """Yield all balanced splits using a fixed seed and the original cluster settings."""
    candidates = restart_candidates(payload)
    config = ControlProgramFitConfig(
        n_restarts=6,
        n_programs=30,
        minimum_restart_coverage=0.7,
        consensus_initializations=10,
        consensus_max_iterations=300,
        consensus_tolerance=1e-4,
    )
    anchors = reference_rows(payload)
    # Tiny fits cost more to coordinate than to solve with a single BLAS thread.
    with threadpool_limits(limits=1):
        for left, right in restart_partitions():
            a = cluster_normalized_programs(candidates[left, ...], config, seed=0)
            b = cluster_normalized_programs(candidates[right, ...], config, seed=0)
            yield compare(a, b, left, right, anchors, device)


@metric(specification=RestartCoverage.remaining)
def completed_partitions(total: Fraction, excluded: Fraction) -> Fraction:
    """Count the complete partitions in the inventory."""
    return total - excluded


@metric(
    specification=Recovery.average,
    requires={"partitions": (completed_partitions, "value")},
)
def mean_recovery(score_sum: Fraction, partitions: Fraction) -> Fraction:
    """Average the single-rounded binary64 recovery values as exact rationals."""
    return score_sum / partitions


@metric(
    specification=Recovery.average,
    requires={"partitions": (completed_partitions, "value")},
)
def mean_matched_cosine(score_sum: Fraction, partitions: Fraction) -> Fraction:
    """Give equal weight to each half-pair's matched cosine mean."""
    return score_sum / partitions


@metric(
    specification=PopulationRate.rate,
    requires={"total": (completed_partitions, "value")},
)
def equal_count_share(kept: Fraction, total: Fraction) -> Fraction:
    """Measure the share of partitions retaining equally many programs."""
    return kept / total


def totals(records):
    """Reconstruct exact sums before dividing by the cited partition count."""
    return {
        "recovery": sum(Fraction(r["recovery"]) for r in records),
        "matched": sum(Fraction(r["matched_cosine"]) for r in records),
        "equal": sum(r["unmatched"] == 0 for r in records),
    }


@build(config=BuildConfig)
def build_matches(context: StageContext[BuildConfig]) -> None:
    """Recluster disjoint candidates and retain the complete match evidence."""
    records = []
    for number, row in enumerate(recover(context.input_file("fit").read_bytes()), 1):
        records.append(row)
        if number == 1 or number % 50 == 0:
            print("Completed split", number, flush=True)
    inventory = list(restart_partitions())
    if [
        (row["left"]["restarts"], row["right"]["restarts"]) for row in records
    ] != inventory or len(records) != 462:
        raise ValueError("Incomplete partition inventory")
    count = context.evaluate(
        completed_partitions,
        len(inventory),
        len(inventory) - len(records),
        require_certified=True,
    )
    context.outputs["matches"].write_text(
        json.dumps(
            {"partitions": records, "count": count.ref.digest},
            separators=(",", ":"),
            allow_nan=False,
        )
    )


@diagnostic(config=DiagnosticConfig)
def measure_recovery(context: StageContext[DiagnosticConfig]) -> None:
    """Bind every mean to the original result from the partition build."""
    panel = json.loads(context.input_file("matches").read_bytes())
    count = context.result("matches", completed_partitions)
    if (
        count.exact("value") != len(panel["partitions"])
        or count.ref.digest != panel["count"]
    ):
        raise ValueError("Partition inventory differs from the build result")
    values = totals(panel["partitions"])
    report = {"count": panel["count"]}
    for key, computation in (
        ("recovery", mean_recovery),
        ("matched", mean_matched_cosine),
        ("equal", equal_count_share),
    ):
        result = context.evaluate(
            computation, values[key], count, require_certified=True
        )
        report[key] = result.ref.digest
    context.outputs["recovery"].write_text(json.dumps(report, sort_keys=True))
