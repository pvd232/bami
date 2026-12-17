"""Bind private oracle output to the authenticated selection and Lean decision."""

import io
import json
import re
import struct
import subprocess
from fractions import Fraction
from pathlib import Path

from bami.diagnostics import portable_reference as ref
from bami.diagnostics import portable_selection

PANEL_SHA256 = "2a5e2e0f017385bc39a9a3b5fa762c91b2a403cfb1732e2e8a1de4e63417efa2"


def _proposal(line: bytes) -> ref.Record:
    key, members, fields, values, words, sign, shortcut = json.loads(line)
    if tuple(fields) != ref.FIELDS or len(values) != 7 or len(words) != 7:
        raise ValueError("ordered fields")
    # Bound integer parsing before Fraction can expand a decimal exponent.
    if any(not re.fullmatch(r"-?[0-9]{1,256}(/[1-9][0-9]{0,255})?", x) for x in values):
        raise ValueError("rational syntax")
    a, b, r, s = map(int, key)
    g, h, i, j = (tuple(map(int, group)) for group in members)
    if min(a, b, r, s, *g, *h, *i, *j) < 0 or any(
        len(w) != 16 or not set(w) <= set("0123456789abcdef")
        for w in (*words, shortcut)
    ):
        raise ValueError("invalid index or word")
    record = ref.Record(
        (a, b, r, s),
        (g, h, i, j),
        tuple(map(Fraction, values)),
        tuple(int(w, 16) for w in words),
        int(sign),
        int(shortcut, 16),
    )
    if line != record.wire():
        raise ValueError("noncanonical record")
    return record


def request(root: Path, proposal: bytes) -> bytes:
    """Expand authenticated source words and transport each proposed row independently."""
    panel = portable_selection.recover_panel(root)
    if panel.fingerprint() != PANEL_SHA256:
        raise ValueError("panel fingerprint")
    data = io.BytesIO()

    def send(value: object) -> None:
        data.write(json.dumps(value, separators=(",", ":")).encode() + b"\n")

    for row in panel.bits:
        send(struct.unpack("<2000I", row))
    for entry, line in zip(panel.entries, io.BytesIO(proposal), strict=True):
        send(entry)
        r = _proposal(line)
        ratios = [(v.numerator, v.denominator) for v in r.exact]
        send([r.key, [r.groups, [ratios, [r.words, [r.sign, r.shortcut]]]]])
    return data.getvalue()


def replay(data: bytes) -> bool:
    """Distinguish a formal rejection from a broken toolchain or malformed stream."""
    proc = subprocess.run(
        ["lake", "env", "lean", "--run", "ReplayReference.lean"],
        cwd=Path(__file__).resolve().parents[3] / "lean",
        input=data,
        capture_output=True,
        timeout=300,
        check=False,
    )
    if proc.stderr or (proc.returncode, proc.stdout) not in (
        (0, b"true\n"),
        (1, b"false\n"),
    ):
        raise RuntimeError(f"reference replay failed ({proc.returncode})")
    return proc.returncode == 0


def lean_decision(root: Path, proposal: bytes) -> bool:
    """Reject invalid proposals before dispatch and fail closed on infrastructure errors."""
    try:
        data = request(root, proposal)
    except ValueError, TypeError, ZeroDivisionError, OverflowError, RecursionError:
        return False
    return replay(data)
