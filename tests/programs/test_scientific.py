"""Test the application policies independently of comparison execution."""

import os
from collections import Counter
from dataclasses import replace
from pathlib import Path
from unittest.mock import call, patch

import pytest
from viper.ontology import ArtifactRef, MetricResult

from bami.diagnostics.portable_selection import Key, Panel, recover_panel
from bami.diagnostics.scientific import FIELD, audit_findings, questions, save_findings


@pytest.fixture(scope="module")
def panel() -> Panel:
    """Reconstruct the real comparison inventory before assigning test references."""
    return recover_panel(Path(os.environ["BAMI_PORTABLE_INPUTS"]))


def inventory(panel: Panel) -> dict[Key, ArtifactRef[MetricResult]]:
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
    assert FIELD == "same_minus_swapped"
    assert pairs["group_by"] != sensitivity["group_by"]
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

    ids = ArtifactRef(digest="a" * 64), ArtifactRef(digest="b" * 64)
    with patch("viper.portable.diagnose", side_effect=ids) as save:
        assert save_findings(sample, records) == ids
        assert save.call_args_list == [
            call(rows, field=FIELD, metadata=pair),
            call(omissions, field=FIELD, metadata=holdout),
        ]
    pairs = (
        FIELD,
        dict(pair),
        tuple(
            tuple(r for r in rows if r.group == group)
            for group in dict.fromkeys(r.group for r in rows)
        ),
    )
    groups = tuple(
        tuple(r for r in omissions if r.group == str(i)) for i in range(1, 13)
    )
    holdouts = FIELD, dict(holdout), groups
    with patch("viper.portable.selections", side_effect=(pairs, holdouts)) as read:
        audit_findings(sample, records, ids)
        assert read.call_args_list == [call(ref, verify=True) for ref in ids]
    for wrong in (holdouts, ("other", dict(pair), pairs[2])):
        with (
            patch("viper.portable.selections", return_value=wrong),
            pytest.raises(ValueError, match="question"),
        ):
            audit_findings(sample, records, ids)
    for wrong_groups in (groups[::-1], groups[1:], (groups[0][1:], *groups[1:])):
        with (
            patch(
                "viper.portable.selections",
                side_effect=(pairs, (FIELD, dict(holdout), wrong_groups)),
            ),
            pytest.raises(ValueError, match="comparison"),
        ):
            audit_findings(sample, records, ids)
