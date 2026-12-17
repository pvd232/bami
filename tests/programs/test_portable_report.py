"""Confirm the table lineage, repeated observations and independent reloading."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from bami.diagnostics import portable_report as r

DATA = Path(os.environ["BAMI_PORTABLE_INPUTS"])
RECORDS = Path(os.environ["BAMI_PORTABLE_RECORDS"])
type Inputs = tuple[list[r.Row], list[r.Row]]


@pytest.fixture(scope="module")
def inputs() -> Inputs:
    """Load the two distinct sources for gap and center data."""
    raw = (RECORDS / "reference.jsonl").read_bytes()
    assert r.source.digest(raw) == r.c.ORACLE
    return [json.loads(line) for line in raw.splitlines()], json.loads(
        (RECORDS / "verification.json").read_bytes()
    )["centers"]


def test_regenerate_from_verified_records(tmp_path: Path, inputs: Inputs) -> None:
    """Rebuild in a new process and check the tables using the isolated oracle."""
    env = {**os.environ, "DEST": str(tmp_path / "tables")}
    cmd = """import os
from pathlib import Path
from bami.diagnostics.portable_report import build
def path(k):return Path(os.environ[k])
build(path("BAMI_PORTABLE_INPUTS"),path("BAMI_PORTABLE_RECORDS"),os.environ["BAMI_PORTABLE_RECEIPT"],path("CHECKER"),path("PROBE"),path("DEST"))
"""
    subprocess.run([sys.executable, "-c", cmd], env=env, check=True)
    dest = Path(env["DEST"])
    expected = r.derive(*inputs, DATA)
    for k, v in expected.items():
        assert (dest / f"{k}.csv").read_bytes() == r._csv(v)
    assert expected["panel"][0]["reversals"] == 41
    assert (
        sum(row["n"] for row in expected["bins"] if row["view"] == "near_zero") == 169
    )
    assert len(expected["pair_omit_one"]) == 51 * 12
    assert len(expected["centers"]) == 171
    assert sum(row["changed"] for row in expected["archive_check"]) == 12407


def test_stale_point(inputs: Inputs) -> None:
    """A center index always follows its source pair."""
    tables = r.derive(*inputs, DATA)
    tables["pairs"][0]["center_index"] += 1
    with pytest.raises(ValueError, match="projections"):
        r.validate(tables, *inputs, DATA)


def test_wrong_bucket(inputs: Inputs) -> None:
    """Shifting a boundary changes the histogram definition."""
    tables = r.derive(*inputs, DATA)
    tables["bins"][0]["upper"] = -0.0899
    with pytest.raises(ValueError, match="projections"):
        r.validate(tables, *inputs, DATA)


def test_substituted_field(inputs: Inputs) -> None:
    """A different score invalidates an otherwise identical summary."""
    tables = r.derive(*inputs, DATA)
    tables["omit_one"][0]["field"] = "same"
    with pytest.raises(ValueError, match="projections"):
        r.validate(tables, *inputs, DATA)


def test_native_upgrade() -> None:
    """A native point in a mixed series retains its displayed guarantee."""
    exact = {"id": 1, "step": 0, "value": 1, "guarantee": r.c.STATUS}
    native = {**exact, "step": 1, "guarantee": "native"}
    rows = [exact, native]
    assert r.checked_series(rows, rows)[1]["guarantee"] == "native"
    with pytest.raises(ValueError, match="series"):
        r.checked_series(rows, [exact, {**native, "guarantee": r.c.STATUS}])


def test_deduplicated_native_values() -> None:
    """Two identical numbers at different steps represent distinct observations."""
    rows = [{"id": 7, "step": i, "value": 1, "guarantee": "native"} for i in (8, 9)]
    with pytest.raises(ValueError, match="series"):
        r.checked_series(rows, rows[:1])
    with pytest.raises(ValueError, match="series"):
        r.checked_series(rows, rows[::-1])


def test_duplicate_member(inputs: Inputs) -> None:
    """A repeated member cannot replace a missing member with the same sign."""
    tables = r.derive(*inputs, DATA)
    group = tables["pairs"][0]
    group["record_ids"] = group["record_ids"].replace("1 2 ", "1 1 ", 1)
    with pytest.raises(ValueError, match="projections"):
        r.validate(tables, *inputs, DATA)
