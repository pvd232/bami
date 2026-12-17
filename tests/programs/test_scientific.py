"""Test the application policies independently of comparison execution."""

import os
from collections import Counter
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import call, patch

import pytest
from viper import portable
from viper.references import ArtifactRef

from bami.diagnostics.portable_selection import Key, Panel, recover_panel
from bami.diagnostics.scientific import audit_findings, questions


@pytest.fixture(scope="module")
def panel() -> Panel:
    """Reconstruct the real comparison inventory before assigning test references."""
    return recover_panel(Path(os.environ["BAMI_PORTABLE_INPUTS"]))


def inventory(panel: Panel) -> dict[Key, ArtifactRef[portable.MetricResult]]:
    """Use distinct result references to isolate the membership check."""
    return {
        key: ArtifactRef(digest=f"{i:064x}") for i, (key, _) in enumerate(panel.entries)
    }


def test_two_questions(panel: Panel) -> None:
    """Independently count pairs and retained observations in each sensitivity group."""
    records = inventory(panel)
    (pairs, rows), (sensitivity, groups) = questions(
        panel, dict(reversed(records.items()))
    )
    assert pairs.field == sensitivity.field == "same_minus_swapped"
    assert [r.metric_id for r in rows] == list(records.values())
    assert len(rows) == 1978 and len(groups) == 12 * len(rows)
    assert len({r.group for r in rows}) == 51
    assert all(r.exclusion is None for r in rows)
    assert Counter(r.metric_id for r in groups if r.exclusion) == Counter(
        dict.fromkeys(records.values(), 2)
    )
    for omitted in range(1, 13):
        assert [
            r.metric_id
            for r in groups
            if r.group == str(omitted) and r.exclusion is None
        ] == [
            ref
            for key, ref in records.items()
            if omitted != key[2] and omitted != key[3]
        ]


def test_reject_inventory(panel: Panel) -> None:
    """Reject dropped or equal-valued duplicate references before grouping."""
    records = inventory(panel)
    last, _ = records.popitem()
    with pytest.raises(ValueError, match="complete"):
        questions(panel, records)
    records[last] = next(iter(records.values()))
    with pytest.raises(ValueError, match="own measurement"):
        questions(panel, records)


def test_audit_inventory(panel: Panel) -> None:
    """Check both verified selections against the independent comparison order."""
    sample = replace(panel, entries=panel.entries[:2])
    records = inventory(sample)
    (pair, rows), (holdout, omissions) = questions(sample, records)

    def plans(
        policy: portable.Diagnostic, observations: tuple[portable.Observation, ...]
    ) -> list[SimpleNamespace]:
        return [
            SimpleNamespace(
                diagnostic=policy,
                group=key,
                members=[
                    (row, "excluded" if row.exclusion else "positive")
                    for row in observations
                    if row.group == key
                ],
            )
            for key in dict.fromkeys(row.group for row in observations)
        ]

    pairs = plans(pair, rows)
    holdouts = plans(holdout, omissions)
    ids = ArtifactRef(digest="a" * 64), ArtifactRef(digest="b" * 64)
    with patch("viper.portable.selections", side_effect=(pairs, holdouts)) as read:
        audit_findings(sample, records, ids)
        assert read.call_args_list == [call(ref, verify=True) for ref in ids]
    with (
        patch("viper.portable.selections", return_value=holdouts),
        pytest.raises(ValueError, match="question"),
    ):
        audit_findings(sample, records, ids)
    with (
        patch("viper.portable.selections", side_effect=(pairs, holdouts[::-1])),
        pytest.raises(ValueError, match="comparison"),
    ):
        audit_findings(sample, records, ids)
