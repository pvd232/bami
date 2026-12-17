"""Verify the retained CPU panel and the scope of its provisional claims."""

import json
import os
from pathlib import Path

import pytest

from bami.diagnostics import portable_comparison as c
from bami.diagnostics import portable_selection as source

type Records = tuple[c.Record, c.Record, bytes, tuple[source.Entry, ...]]

DATA = Path(os.environ["BAMI_PORTABLE_INPUTS"])
RECORDS = Path(os.environ["BAMI_PORTABLE_RECORDS"])
ARGS = (
    DATA,
    RECORDS,
    os.environ["BAMI_PORTABLE_RECEIPT"],
    Path(os.environ["CHECKER"]),
    Path(os.environ["PROBE"]),
)


@pytest.fixture(scope="module")
def entries() -> tuple[source.Entry, ...]:
    """Derive the selection independently of the retained rows."""
    return source.recover_panel(DATA).entries


@pytest.fixture
def records(
    entries: tuple[source.Entry, ...],
) -> tuple[c.Record, c.Record, bytes, tuple[source.Entry, ...]]:
    """Give each rejection case a private decoded copy."""
    return (
        json.loads((RECORDS / "measurement.json").read_bytes()),
        json.loads((RECORDS / "verification.json").read_bytes()),
        (RECORDS / "reference.jsonl").read_bytes(),
        entries,
    )


def test_verify_every_field_and_sign() -> None:
    """Compare all seven exact rationals and final words before counting signs."""
    row = c.reopen(*ARGS)
    assert len(row["rows"]) == 1978
    assert [sum(x[5] == sign for x in row["rows"]) for sign in (1, -1, 0)] == [
        1937,
        41,
        0,
    ]


def test_duplicate_instead_of_missing(records: Records) -> None:
    """Preserving the row count alone gives incomplete coverage."""
    records[0]["rows"][1] = records[0]["rows"][0]
    with pytest.raises(ValueError, match="selection"):
        c.compare(*records)


def test_native_row(records: Records) -> None:
    """A native route lacks the exact guarantee."""
    records[1]["route"] = "native"
    with pytest.raises(ValueError, match="route"):
        c.compare(*records)


def test_one_changed_bit(records: Records) -> None:
    """Even colluding substitutions fail against the independent oracle."""
    for worker in records[:2]:
        field = worker["rows"][0][4]
        field[6] = f"{int(field[6], 16) ^ 1:016x}"
    with pytest.raises(ValueError, match="oracle"):
        c.compare(*records)


def test_stale_selection(records: Records) -> None:
    """Keep the key and move one of its candidate positions."""
    records[0]["rows"][0][1][0][0] += 1
    with pytest.raises(ValueError, match="selection"):
        c.compare(*records)


def test_host_closure_without_translation() -> None:
    """The offline reader emits provisional results only."""
    with pytest.raises(ValueError, match="provisional"):
        c.reopen(*ARGS, status="host-certified")


def test_host_closure_without_checker() -> None:
    """A host receipt alone leaves independent certification open."""
    with pytest.raises(ValueError, match="provisional"):
        c.reopen(*ARGS, status="independently-certified")


def test_shared_execution(records: Records) -> None:
    """Independent execution identities are mandatory."""
    records[1]["scope"]["execution"] = records[0]["scope"]["execution"]
    with pytest.raises(ValueError, match="shared execution"):
        c.compare(*records)


def test_unpriced_choice(records: Records) -> None:
    """Changing the recorded winner contradicts the price table."""
    records[0]["full"]["decisions"][13][1] = 1
    with pytest.raises(ValueError, match="invalid decision"):
        c.compare(*records)
