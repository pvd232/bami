"""Independent PM reference, boundary cases and negative evidence."""

import ast
import hashlib
import json
import os
import struct
import subprocess
import sys
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path

import pytest

from bami.diagnostics import portable_reference as ref
from bami.diagnostics import portable_selection
from bami.diagnostics import reference_replay as proof


def _root() -> Path:
    return Path(os.environ["BAMI_PORTABLE_INPUTS"])


type Saved = tuple[ref.Source, tuple[ref.Record, ...]]


@pytest.fixture(scope="module")
def saved() -> Saved:
    """Load the independent reference once per test module."""
    src = ref.source(_root())
    return src, ref.reference(src)


def test_exact_keyed_reference(saved: Saved):
    """Cross-check source bytes, ordered outputs, conversion and the proved decision."""
    src, rows = saved
    panel = portable_selection.recover_panel(_root())
    assert (src.genes, src.labels, src.rows, src.entries) == (
        panel.genes,
        panel.labels,
        panel.bits,
        panel.entries,
    )
    observed = subprocess.run(
        [sys.executable, "-I", "-B", "-S", "-v", ref.__file__, str(_root())],
        capture_output=True,
        check=True,
        timeout=120,
    )
    modules = {
        line.split("'")[1].split(".")[0]
        for line in observed.stderr.decode().splitlines()
        if line.startswith("import '")
    }
    assert {"fractions", "zipfile", "struct"} <= modules
    assert modules <= sys.stdlib_module_names | {
        "_frozen_importlib",
        "_frozen_importlib_external",
    }
    raw = observed.stdout
    assert raw == b"".join(r.wire() for r in rows)
    assert hashlib.sha256(raw).hexdigest() == (
        "46a659d3e09619824778f191056d1a5687266088ec81c833dd0ec2b2593e46ef"
    )
    ref.verify(src, raw)
    assert proof.lean_decision(_root(), raw)
    assert len(rows) == 1978 and sum(len(r.words) for r in rows) == 13846
    for r in rows:
        assert r.words == tuple(
            int.from_bytes(struct.pack(">d", float(x)), "big") for x in r.exact
        )
        assert r.shortcut == int.from_bytes(
            struct.pack(">d", float(r.exact[4]) - float(r.exact[5])), "big"
        )
    assert sum(r.shortcut != r.words[-1] for r in rows) == 1616


def test_premature_rounding(saved: Saved):
    """Reject substitution of the separately rounded gap at the sentinel."""
    src, rows = saved
    (row,) = [r for r in rows if r.key == ref.SENTINEL]
    assert (row.words[-1], row.shortcut) == (0x3FB705674BE9F9FF, 0x3FB705674BE9FA00)
    bad = replace(row, words=(*row.words[:-1], row.shortcut))
    proposal = b"".join((bad if r == row else r).wire() for r in rows)
    assert proof.replay(proof.request(_root(), proposal)) is False
    with pytest.raises(ValueError, match="13, 15, 5, 7"):
        ref.verify(src, proposal)


def test_mistaken_winner(saved: Saved):
    """Reject exchanged winners even when aggregate counts match."""
    src, rows = saved
    # Exchange opposite signs to preserve the complete inventory.
    other = next(r for r in rows if r.sign != rows[0].sign)
    proposal = b"".join(
        (replace(r, sign=-r.sign) if r in (rows[0], other) else r).wire() for r in rows
    )
    assert proof.replay(proof.request(_root(), proposal)) is False
    with pytest.raises(ValueError, match="reference mismatch"):
        ref.verify(src, proposal)


def test_reused_evaluator():
    """Inspect direct dependencies and reject a contaminated interpreter."""
    tree = ast.parse(Path(ref.__file__).read_bytes())
    dependencies = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            dependencies.update(alias.name for alias in node.names)
        if isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module is not None
            dependencies.add(node.module)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"__import__", "eval", "exec", "compile"}
    assert dependencies == {
        "ast",
        "csv",
        "hashlib",
        "io",
        "json",
        "struct",
        "sys",
        "dataclasses",
        "fractions",
        "functools",
        "itertools",
        "pathlib",
        "zipfile",
    }
    code = "import runpy,sys;sys.modules['viper.evaluator']=object();runpy.run_path(sys.argv[1],run_name='__main__')"
    p = subprocess.run(
        [sys.executable, "-I", "-B", "-S", "-c", code, ref.__file__, str(_root())],
        capture_output=True,
        check=False,
    )
    assert (
        p.returncode != 0
        and b"independent interpreter required" in p.stderr
        and not p.stdout
    )


def test_boundaries():
    """Exercise ties of both parities, exponent carry, signed underflow and overflow."""
    for x, w in [
        (F(0), 0),
        (F(1, 2**1075), 0),
        (F(3, 2**1075), 2),
        (F(2**53 - 1, 2**1075), 1 << 52),
        (F(1) + F(1, 2**53), 0x3FF0000000000000),
        (F(1) + F(3, 2**53), 0x3FF0000000000002),
        (F(2) - F(1, 2**53), 0x4000000000000000),
        (F(2**1024 - 2**971), 0x7FEFFFFFFFFFFFFF),
    ]:
        assert ref.encode(x) == w
        assert ref.encode(-x) == (w | (1 << 63) if x else 0)
    with pytest.raises(OverflowError):
        ref.encode(F(2**1024 - 2**970))
    assert [
        ref.units(i) for i in (0, 1, 1 << 23, 0x80000000, 0xBF800000, 0x7F7FFFFF)
    ] == [0, 1, 1 << 23, 0, -(1 << 149), (2**24 - 1) << 253]
    for i in (-1, 1 << 32, 0xFF800000, 0x7FC00000):
        with pytest.raises(ValueError):
            ref.units(i)


def test_unequal_denominators_and_tie():
    """Check member counts, exact cancellation and empty group rejection."""
    raw = tuple(struct.pack("<f", x) + bytes(7996) for x in (1, 0, -1, 2))
    calc = ref.Arithmetic(ref.Source(raw, (), (), ()))
    result = calc.record((1, 2, 1, 2), ((0, 1, 3), (2,), (0,), (1, 3)))
    assert result.exact == (1, -1, 1, -1, 0, 0, 0) and result.sign == 0
    assert calc.dot((0, 1, 1), (0, 3)) == F(1, 2)
    assert calc.dot((0, 1, 2), (0,)) == 0
    assert calc.dot((0, 1, 1), (0,)) == F(1, 3)
    mixed = calc.record((1, 2, 1, 2), ((0, 1, 1), (2,), (3,), (0, 1)))
    assert mixed.exact == (F(2, 3), F(-1, 2), F(1, 6), -2, F(1, 12), F(-11, 12), 1)
    with pytest.raises(ValueError):
        calc.dot((), (0,))


def test_changed_coordinate(saved: Saved) -> None:
    """Keep the inventory fixed while changing a selected original word."""
    _, rows = saved
    stream = proof.request(_root(), b"".join(r.wire() for r in rows)).splitlines()
    index = rows[0].groups[0][0]
    words = json.loads(stream[index])
    words[0] = 0x3F800000 if words[0] != 0x3F800000 else 0
    stream[index] = json.dumps(words).encode()
    assert proof.replay(b"\n".join(stream) + b"\n") is False


def test_history(saved: Saved) -> None:
    """Compare the archived floating-point report separately from the exact oracle."""
    _, rows = saved
    changes = [0] * 7
    for r, old in zip(
        rows, ref.archive(_root(), "restart-comparisons.csv"), strict=True
    ):
        assert old["higher_score"] == {-1: "swapped", 0: "tie", 1: "same"}[r.sign]
        for i, field in enumerate(ref.FIELDS):
            historical = int.from_bytes(struct.pack(">d", float(old[field])), "big")
            changes[i] += int(r.words[i] != historical)
    assert changes == [1659, 1642, 1876, 1887, 1555, 1832, 1956]


def test_malformed(saved: Saved) -> None:
    """Reject truncated, noncanonical, reordered and surplus records."""
    _, rows = saved
    raw = b"".join(r.wire() for r in rows)
    for bad in (
        b"",
        raw[:-1],
        raw + rows[0].wire(),
        b" " + raw,
        raw.replace(b'"same","swapped"', b'"swapped","same"', 1),
    ):
        assert proof.lean_decision(_root(), bad) is False


def test_source_pins(tmp_path: Path) -> None:
    """Reject a changed payload for every independently pinned input."""
    for name in ref.PINS:
        (tmp_path / name).write_bytes(b"changed")
        with pytest.raises(ValueError, match="source mismatch"):
            ref.pinned(tmp_path, name)


def test_changed_field(saved: Saved) -> None:
    """Exercise a non-gap rounding cell while preserving every inventory count."""
    _, rows = saved
    first = rows[0]
    bad = replace(first, words=(first.words[0] ^ 1, *first.words[1:]))
    proposal = bad.wire() + b"".join(r.wire() for r in rows[1:])
    assert proof.replay(proof.request(_root(), proposal)) is False
