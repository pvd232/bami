"""Check the additional CPU replay independently of the saved paper report."""

from fractions import Fraction as Q

import numpy as np
import pytest
from viper._portable_sharing import Scope

from bami.diagnostics import column_replay as replay
from bami.diagnostics import portable_comparison as comparison
from bami.diagnostics import portable_selection as source


def test_stable_exact_fields() -> None:
    """Put large neighboring products in one binary64 bin and preserve the gap."""
    x = 2**110
    rows, signs, order = replay._evaluate(
        np.array(
            [[x + 1, x, x, x], [x, x, x, x + 1], [x, x, x, x], [x + 1, x, x, x]], object
        ),
        x,
    )
    assert signs.tolist() == [1, -1, 0, 1]
    assert order.tolist() == [1, 2, 0, 3]
    assert rows[0][-1] == Q(1, 2 * x) and rows[0][4] - rows[0][5] == rows[0][-1]
    assert float(rows[0][4]) == float(rows[0][5])
    with pytest.raises(ValueError, match="four original"):
        replay._evaluate(np.ones((3, 3)), 1)


@pytest.mark.parametrize("fault", ["pid", "worker", "oracle", "rank"])
def test_compare_workers(fault: str) -> None:
    """Reject repeated processes, substituted scopes and changed responses."""
    scopes = tuple(
        Scope(str(i), "panel", "auth", role, str(i))
        for i, role in enumerate(comparison.ROLES)
    )
    rows: list[comparison.Record] = [
        {"pid": i, "scope": vars(s), "oracle": comparison.ORACLE, "rank": "a"}
        for i, s in enumerate(scopes)
    ]
    replay._compare(scopes, rows)
    field = "scope" if fault == "worker" else fault
    rows[1][field] = rows[0][field] if fault in ("pid", "worker") else "b"
    with pytest.raises(ValueError):
        replay._compare(scopes, rows)


@pytest.mark.parametrize("key", ["rank", "fields", "counts", "products"])
def test_parent_reference(key: str) -> None:
    """Require the report to agree with independently recovered values."""
    rows = [[None, None, None, [v]] for v in ("1/2", "0", "-1/2", "1/2")]
    good: comparison.Record = {
        "rank": source.digest(source.canonical([2, 1, 0, 3])),
        "fields": 28,
        "products": 4639,
        "counts": [2, 1, 1],
    }
    replay._reference(rows, good)
    with pytest.raises(ValueError, match="reference disagreement"):
        replay._reference(rows, {**good, key: 0})
