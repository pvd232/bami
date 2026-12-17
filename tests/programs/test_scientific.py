"""Test the application policies independently of comparison execution."""

import os
from collections import Counter
from pathlib import Path

import pytest
from viper.references import LocalFileRef, ResolvedFileRef

from bami.diagnostics.portable_selection import Key, Panel, recover_panel
from bami.diagnostics.scientific import questions


@pytest.fixture(scope="module")
def panel() -> Panel:
    """Reconstruct the real comparison inventory before assigning test references."""
    return recover_panel(Path(os.environ["BAMI_PORTABLE_INPUTS"]))


def inventory(panel: Panel) -> dict[Key, ResolvedFileRef]:
    """Use equal payloads at distinct addresses to isolate the membership check."""
    return {
        key: ResolvedFileRef(
            sha256="1" * 64,
            bytes=1,
            stored_at=LocalFileRef(
                workspace="/tmp", commit="2" * 64, path=f"fixture/{i}.json"
            ),
        )
        for i, (key, _) in enumerate(panel.entries)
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
