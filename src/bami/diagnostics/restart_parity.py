"""Check the saved restart study across independent VIPER executions."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from bami.diagnostics.restart_panel import canonical
from bami.diagnostics.restart_report import replay
from bami.diagnostics.restart_scores import FIELDS

BASELINE = "736cd5dcc64808368b1bebff624b5d42017f398da41d9bcb7a4c457a8cdc2959"
OWNERS = ("execution", "verification", "diagnostic", "report")


def observations(report: dict[str, Any]) -> tuple[dict[str, Any], set[str]]:
    """Compare authenticated results across runs using original occurrence positions."""
    result = json.loads(canonical(report))
    # The baseline hash authenticates its verifier. Replay authenticates the
    # candidate's verifier against its own registry before we compare results.
    del result["receipt"]["checker"]
    owners = {result["receipt"].pop(field) for field in OWNERS}
    if len(owners) != len(OWNERS):
        raise ValueError("shared execution or publication identity")
    rows = result["measurements"]
    seen: set[int] = set()
    for item in result["views"]["reversals"]:
        position = item["position"]
        if (
            type(position) is not int
            or not 0 <= position < len(rows)
            or position in seen
        ):
            raise ValueError("invalid or repeated reversal position")
        seen.add(position)
        row = rows[position]
        if item["citation"] != row["citation"] or item["key"] != row["key"]:
            raise ValueError("reversal points to another observation")
        item["citation"]["digest"] = item["position"]
    for position, row in enumerate(rows):
        ref = row["citation"]
        if ref["digest"] in owners or ref["selector"] != [FIELDS[-1]]:
            raise ValueError("reused owner or unexpected field")
        owners.add(ref["digest"])
        ref["digest"] = position
    return result, owners


def check(baseline: Path, candidate: Path) -> dict[str, int | str]:
    """Check the numerical streams, full report and execution independence."""
    # 1. Authenticate the frozen report before using its ordered observations.
    raw = (baseline / "report.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASELINE:
        raise ValueError("different baseline")
    receipt = json.loads((candidate / "receipt.json").read_bytes())
    # 2. Replay VIPER's catalog to check every owner, producer, field and view.
    verified = replay(candidate, receipt)
    if canonical(verified) != (candidate / "report.json").read_bytes():
        raise ValueError("candidate report differs from authenticated replay")
    # 3. Compare positions under the bijection between fresh metric owners.
    old, old_owners = observations(json.loads(raw))
    new, new_owners = observations(verified)
    if not old_owners.isdisjoint(new_owners):
        raise ValueError("candidate reused baseline owners")
    if canonical(new) != canonical(old):
        raise ValueError("different measurements, links, groups or views")
    # 4. Check both numerical streams against their original bytes and hashes.
    for field, name in (
        ("reference", "reference.jsonl"),
        ("worker", "measurement.records.jsonl"),
    ):
        data = (candidate / name).read_bytes()
        if (
            data != (baseline / name).read_bytes()
            or hashlib.sha256(data).hexdigest() != receipt[field]
        ):
            raise ValueError(f"numerical stream changed at {name}")
    return {
        "baseline_report_sha256": BASELINE,
        "observable_sha256": hashlib.sha256(canonical(new)).hexdigest(),
        "distinct_fresh_owners": len(new_owners),
        "comparisons": len(new["measurements"]),
        "groups": len(new["groups"]),
        "views": len(new["views"]),
        "reversal_links": len(new["views"]["reversals"]),
        "report": receipt["report"],
    }
