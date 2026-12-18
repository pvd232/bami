"""Falsify report equivalence with duplicate values at distinct positions."""

from typing import Any

import pytest

from bami.diagnostics.restart_parity import observations


def pair(prefix: str) -> dict[str, Any]:
    """Build two equal gaps with distinct immutable producers."""
    refs = [{"digest": prefix + k, "selector": ["same_minus_swapped"]} for k in "ab"]
    receipt = {
        k: prefix + k for k in ("execution", "verification", "diagnostic", "report")
    }
    return {
        "receipt": {**receipt, "checker": "a" * 64},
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


def test_verifier_is_local_to_the_authenticated_run() -> None:
    """Compare outputs across builds while retaining each original receipt."""
    first = pair("old")
    second = pair("new")
    second["receipt"]["checker"] = "b" * 64
    assert observations(first)[0] == observations(second)[0]
    assert first["receipt"]["checker"] == "a" * 64
    assert second["receipt"]["checker"] == "b" * 64
    second["receipt"]["panel"] = "c" * 64
    assert observations(first)[0] != observations(second)[0]


@pytest.mark.parametrize("position", [-2, False, 2, 0])
def test_invalid_reversal_position(position: int) -> None:
    """Reject repeated chart links and Python index aliases."""
    sample = pair("run")
    links = sample["views"]["reversals"]
    links.append({**links[0], "position": position})
    with pytest.raises(ValueError, match="reversal position"):
        observations(sample)
