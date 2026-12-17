"""Exercise replay against a real catalog when available and tiny examples everywhere."""

import json
import os
from fractions import Fraction
from pathlib import Path

import pytest
from viper.ontology import ArtifactRef, PublicationError

from bami.diagnostics.restart_report import render, replay, views
from bami.diagnostics.restart_scores import bits, summarize


def test_report_identity() -> None:
    """Keep identical negatives in their original positions on the chart."""
    row = (Fraction(-1, 2),) * 7
    scores = tuple(((1, 2, i, i + 1), row) for i in range(1, 12))
    gaps = tuple(
        (str(i), ArtifactRef(digest=f"{i:064x}").select("gap"))
        for i in range(len(scores))
    )
    view = views(scores, summarize(scores), gaps)
    assert [r["position"] for r in view["reversals"]] == list(range(11))
    assert len({r["citation"]["digest"] for r in view["reversals"]}) == 11
    assert render(view).count("<i style=") == 11
    assert bits(Fraction("-0.09391257970975586")) == 13814803572061720872


def test_production_replay() -> None:
    """Check the retained real panel independently of the fit and the checker."""
    if "BAMI_REPORT" not in os.environ:
        pytest.skip("set BAMI_REPORT to an existing report directory")
    root = Path(os.environ["BAMI_REPORT"])
    receipt = json.loads((root / "receipt.json").read_bytes())
    report = replay(root, receipt)
    assert report["views"]["overview"]["rate"] == "41/1978"
    assert len(report["groups"]) == 64
    row = next(r for r in report["measurements"] if r["key"] == (13, 15, 5, 6))
    assert row["binary64"]["same_minus_swapped"] == 13814803572061720872
    for key in (
        "execution",
        "checker",
        "verification",
        "diagnostic",
        "report",
        "reference",
        "worker",
        "panel",
        "archive",
        "exact_mismatches",
    ):
        with pytest.raises((ValueError, PublicationError)):
            replay(root, {**receipt, key: "e" * 64})
