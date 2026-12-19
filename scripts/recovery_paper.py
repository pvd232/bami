"""Verify the consensus recovery graph and generate Section 2.2 from its data.

From the BAMI root, run python -m scripts.control_recovery. Use its run ID with
python -m scripts.verify_restart_similarity --run 01MA5BMMX54TYC7QWYDHX6JW5S \
    --coverage-run 01MA5BPWJE4D9H7H5GM9SKDDR4 --recovery-run "$RECOVERY_ID"
Add --check to verify existing paper files. With --cpu-replay FILE, compare an
existing JSONL replay instead of recomputing it. The CPU replay uses the same pinned
inputs/control_programs.npz as the GPU build.
"""

import json
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from statistics import mean, median

from viper import api, artifact, metrics
from viper.ontology import ArtifactRef

from bami.diagnostics.consensus_matching import PAIRS, classify
from bami.diagnostics.recovery_stage import (
    completed_partitions,
    equal_count_share,
    mean_matched_cosine,
    mean_recovery,
    recover,
    totals,
)

NUMBERS = Path("paper/latex/recovery.tex")


def summarize(records):
    """Summarize the finite split distribution and post-match nearest centers."""
    sizes = [len(r[side]["retained"]) for r in records for side in ("left", "right")]
    pairs = {}
    for i, (a, b) in enumerate(PAIRS):
        sl = slice(i * 2, i * 2 + 2)
        counts = Counter(
            classify(
                r["reference_left"][sl],
                r["reference_right"][sl],
                {tuple(p) for p in r["matches"]},
            )
            for r in records
        )
        pairs[f"{a}/{b}"] = {
            k: counts[k] for k in ("aligned", "same_neighbor", "swapped", "other")
        }
    scores = [r["recovery"] for r in records]
    matched = sum(len(r["matches"]) for r in records)
    return {
        "splits": len(records),
        "sizes": dict(sorted(Counter(sizes).items())),
        "equal_count": sum(r["unmatched"] == 0 for r in records),
        "mean_recovery": mean(scores),
        "median_recovery": median(scores),
        "min_recovery": min(scores),
        "max_recovery": max(scores),
        "mean_matched_cosine": mean(r["matched_cosine"] for r in records),
        "matched_pairs": matched,
        "mutual_pairs": sum(r["mutual"] for r in records),
        "unmatched_centers": sum(r["unmatched"] for r in records),
        "total_centers": sum(sizes),
        "mean_margin": mean(x for r in records for x in r["margins"]),
        "reference_pairs": pairs,
    }


def render(stats):
    """Produce the descriptive counts and margins beside the certified means."""
    sizes = sorted(map(int, stats["sizes"]))
    commands = {
        "SmallestHalf": min(sizes),
        "LargestHalf": max(sizes),
        "MedianRecovery": format(stats["median_recovery"], ".4f"),
        "LowestRecovery": format(stats["min_recovery"], ".4f"),
        "HighestRecovery": format(stats["max_recovery"], ".4f"),
        "UnmatchedCenters": stats["unmatched_centers"],
        "AllCenters": stats["total_centers"],
        "MutualMatches": stats["mutual_pairs"],
        "MatchedPairs": stats["matched_pairs"],
        "NeighborMargin": format(stats["mean_margin"], ".4f"),
    }
    lines = [rf"\newcommand{{\{name}}}{{{value}}}" for name, value in commands.items()]
    lines.append(r"\newcommand{\RecoveryRows}{%")
    for pair, counts in stats["reference_pairs"].items():
        values = [counts[k] for k in ("aligned", "same_neighbor", "swapped", "other")]
        lines.append(" & ".join([pair, *map(str, values)]) + r" \\")
    lines.append("}")
    return ("\n".join(lines) + "\n").encode()


def canonical(row):
    """Encode partition evidence with deterministic object key order."""
    return json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False)


def compare_replay(records, cpu):
    """Require field-for-field agreement including every matrix and local label."""
    digest = sha256()
    for i, (saved, replayed) in enumerate(zip(records, cpu, strict=True), 1):
        encoded = canonical(saved)
        if encoded != canonical(replayed):
            raise ValueError(f"GPU and CPU evidence differ in partition {i}")
        digest.update((encoded + "\n").encode())
    if len(records) != 462:
        raise ValueError("Expected the complete balanced panel")
    return digest.hexdigest()


def bind_recovery(paper, run, check, cpu_replay=None):
    """Replay both stages and add their four certified measurements to the paper."""
    # 1. Resolve both artifacts through their stage IDs on one successful run.
    panel = json.loads(artifact(run, "matches", stage="build_matches").read_bytes())
    refs = json.loads(artifact(run, "recovery", stage="measure_recovery").read_bytes())
    rows = panel["partitions"]
    graph = api.lineage(run=run)
    ids = {
        node.citation.digest: node.node_id
        for node in graph.nodes
        if node.kind == "metric_result" and node.citation is not None
    }
    if (
        len(ids) != 4
        or set(ids) != set(refs.values())
        or panel["count"] != refs["count"]
    ):
        raise ValueError("Recovery results differ from the cited run")
    edges = {
        (e.source, e.target, e.field, e.argument)
        for e in graph.edges
        if e.relation == "consumes" and e.field is not None
    }
    if edges != {
        (ids[refs["count"]], ids[refs[key]], "value", arg)
        for key, arg in (
            ("recovery", "partitions"),
            ("matched", "partitions"),
            ("equal", "total"),
        )
    }:
        raise ValueError("Unexpected upstream count reference")

    # 2. Check exact rational aggregates from the saved binary64 partition values.
    values = totals(rows)
    bindings = (
        ("PartitionCount", "count", completed_partitions, None),
        ("MeanRecovery", "recovery", mean_recovery, ".4f"),
        ("MatchedCosine", "matched", mean_matched_cosine, ".4f"),
        ("EqualCountShare", "equal", equal_count_share, ".1%"),
    )
    metrics.compile_many(*(binding[2] for binding in bindings))
    for command, key, computation, style in bindings:
        result = metrics.load(ArtifactRef(digest=refs[key]))
        expected = len(rows) if key == "count" else Fraction(values[key], len(rows))
        if result.status != "certified" or result.exact("value") != expected:
            raise ValueError(f"Incorrect {command}")
        paper.bind(command, computation=computation, result=result, format=style)

    # 3. Recluster from the archived candidates on CPU before writing the paper.
    if cpu_replay is None:
        payload = Path("inputs/control_programs.npz").read_bytes()
        digest = compare_replay(rows, recover(payload, device="cpu"))
    else:
        # A separately launched CPU worker may have finished the same enumeration.
        # This mode compares the supplied rows; omit the flag for a fresh replay.
        with cpu_replay.open() as stream:
            digest = compare_replay(rows, (json.loads(line) for line in stream))
    stats = summarize(rows)
    print("Recovery", run, digest, json.dumps(stats), flush=True)
    generated = render(stats)
    if check:
        if NUMBERS.read_bytes() != generated:
            raise ValueError("Recovery table differs from replay")
    else:
        NUMBERS.write_bytes(generated)
