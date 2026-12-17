"""Falsify report equivalence with duplicate values at distinct positions."""

from typing import Any

import pytest

from bami.diagnostics.restart_parity import observations


def pair(prefix: str) -> dict[str, Any]:
    """Build two equal gaps with distinct immutable producers."""
    refs = [{"digest": prefix + k, "selector": ["same_minus_swapped"]} for k in "ab"]
    return {
        "receipt": {
            k: prefix + k for k in ("execution", "verification", "diagnostic", "report")
        },
        "measurements": [
            {"key": [i], "gap": "-1", "citation": ref} for i, ref in enumerate(refs)
        ],
        "views": {
            "reversals": [{"position": 0, "key": [0], "citation": refs[0].copy()}]
        },
    }


def test_fresh_owners_preserve_observations() -> None:
    """Fresh publications can agree while retaining distinct owners."""
    left, old = observations(pair("old"))
    right, new = observations(pair("new"))
    assert old.isdisjoint(new)
    assert len(old) == len(new) == 6
    assert left == right
    changed = pair("new")
    changed["measurements"][0]["gap"] = "-2"
    assert left != observations(changed)[0]


def test_reject_substitution() -> None:
    """Equal values cannot justify a different source, position or field."""
    sample = pair("run")
    first, second = sample["measurements"]
    sample["views"]["reversals"][0]["citation"] = second["citation"]
    with pytest.raises(ValueError, match="another observation"):
        observations(sample)
    sample["views"]["reversals"][0]["citation"] = first["citation"]
    second["citation"]["selector"] = ["swapped"]
    with pytest.raises(ValueError, match="unexpected field"):
        observations(sample)
    second["citation"] = first["citation"]
    with pytest.raises(ValueError, match="reused owner"):
        observations(sample)


@pytest.mark.parametrize("position", [-1, False, 2, 0.0])
def test_only_original_positions(position: object) -> None:
    """A Python index can select a real row while violating the citation type."""
    report = pair("run")
    item = report["views"]["reversals"][0]
    if position == -1:
        last = report["measurements"][-1]
        item.update(key=last["key"], citation=last["citation"])
    item["position"] = position
    with pytest.raises(ValueError, match="invalid original position"):
        observations(report)


def test_duplicate_reversal() -> None:
    """An exact copy of a citation cannot count as a second reversal."""
    report = pair("run")
    view = report["views"]["reversals"]
    view.append(view[0].copy())
    with pytest.raises(ValueError, match="duplicate reversal"):
        observations(report)
