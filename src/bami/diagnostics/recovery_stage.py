"""Reconstruct disjoint consensus models and record their comparison in VIPER."""

import json
from io import BytesIO
from statistics import mean

import numpy as np
from threadpoolctl import threadpool_limits
from viper.config import DiagnosticConfig
from viper.metrics import observation
from viper.stages import StageContext, diagnostic

from bami.data.control_programs import (
    ControlProgramFitConfig,
    cluster_normalized_programs,
)
from bami.diagnostics.consensus_matching import ANCHORS, compare, integer_rows
from bami.diagnostics.consensus_recovery import restart_candidates, restart_partitions
from bami.diagnostics.population_rate import population_rate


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


@observation
def recovery_summary(
    scores: tuple, agreement: tuple, unmatched: tuple
) -> dict[str, float]:
    """Weight every partition equally and count equal retained cardinalities."""
    return {
        "recovery": mean(scores),
        "matched_cosine": mean(agreement),
        "equal_count": float(unmatched.count(0)),
    }


@diagnostic(config=DiagnosticConfig)
def measure_recovery(context: StageContext[DiagnosticConfig]) -> None:
    """Persist all labels, matches and cosine scores alongside the count ratio."""
    records = []
    for number, row in enumerate(recover(context.input_file("fit").read_bytes()), 1):
        records.append(row)
        if number == 1 or number % 50 == 0:
            print("Completed split", number, flush=True)
    if len(records) != 462:
        raise ValueError("Incomplete partition inventory")
    summary = context.evaluate(
        recovery_summary,
        tuple(r["recovery"] for r in records),
        tuple(r["matched_cosine"] for r in records),
        tuple(r["unmatched"] for r in records),
    )
    count = summary["equal_count"]
    if count is None or count != int(count):
        raise ValueError("Invalid equal-count total")
    rate = context.evaluate(
        population_rate, int(count), len(records), require_certified=True
    )
    report = {
        "partitions": records,
        "summary": summary.ref.digest,
        "rate": rate.ref.digest,
    }
    context.outputs["recovery"].write_text(
        json.dumps(report, separators=(",", ":"), allow_nan=False)
    )
