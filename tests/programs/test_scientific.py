"""Test the application policies independently of comparison execution."""

import os
from collections import Counter
from dataclasses import replace
from pathlib import Path
from unittest.mock import call, patch

import pytest
from viper.ontology import ArtifactRef, MetricResult

from bami.diagnostics.restart_panel import Key, Panel, recover_panel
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
    assert len(rows) == 51 and sum(map(len, rows.values())) == 1978
    for pair, members in rows.items():
        assert members == tuple(
            (f"{a}/{b}@{r}/{s}", ref)
            for (a, b, r, s), ref in records.items()
            if f"{a}/{b}" == pair
        )
    assert len(groups) == 12
    assert Counter(
        ref for group in groups.values() for _, ref, *reason in group if reason
    ) == Counter(dict.fromkeys(records.values(), 2))
    for omitted in range(1, 13):
        assert [ref for _, ref, *reason in groups[str(omitted)] if not reason] == [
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
    records[last] = next(iter(records.values())).select(FIELD)
    with pytest.raises(ValueError, match="whole metric"):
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
    with patch("viper.diagnostics.diagnose", side_effect=ids) as save:
        assert save_findings(sample, records) == ids
        assert save.call_args_list == [
            call(rows, field=FIELD, metadata=pair),
            call(omissions, field=FIELD, metadata=holdout),
        ]
    pairs = FIELD, dict(pair), rows
    groups = omissions
    holdouts = FIELD, dict(holdout), groups
    with patch("viper.diagnostics.selections", side_effect=(pairs, holdouts)) as read:
        audit_findings(sample, records, ids)
        assert read.call_args_list == [call(ref, verify=True) for ref in ids]
    for wrong in (holdouts, ("other", dict(pair), pairs[2])):
        with (
            patch("viper.diagnostics.selections", return_value=wrong),
            pytest.raises(ValueError, match="question"),
        ):
            audit_findings(sample, records, ids)
    for wrong_groups in (
        dict(reversed(tuple(groups.items()))),
        dict(tuple(groups.items())[1:]),
        {**groups, "1": groups["1"][1:]},
        {
            **groups,
            "1": (
                (groups["1"][0][0], groups["1"][0][1], "different reason"),
                *groups["1"][1:],
            ),
        },
    ):
        with (
            patch(
                "viper.diagnostics.selections",
                side_effect=(pairs, (FIELD, dict(holdout), wrong_groups)),
            ),
            pytest.raises(ValueError, match="comparison"),
        ):
            audit_findings(sample, records, ids)
