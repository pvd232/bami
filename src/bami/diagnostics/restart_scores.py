"""Measure the pinned restart panel with VIPER and compare its exact values to Lean."""

from __future__ import annotations

import csv
import json
import struct
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

import numpy as np
from viper import compiler

from .restart_panel import (
    COMPARISONS,
    FIT_PANEL,
    ROLES,
    Entry,
    Key,
    Panel,
    canonical,
    digest,
    recover_panel,
)

FIELDS = (
    "a_r_a_s",
    "b_r_b_s",
    "a_r_b_s",
    "b_r_a_s",
    "same",
    "swapped",
    "same_minus_swapped",
)
ARCHIVE = "ada15cd2168ba6dcfa339f92ce578f5bb619a6688d7bc91d862d70792cf4cf99"
REFERENCE = "46a659d3e09619824778f191056d1a5687266088ec81c833dd0ec2b2593e46ef"
WORKER = "31f50f8532d72f2368e58f8eb6e6d7045067d87ba211cdbe9ac192b22964c970"
type Row = tuple[Fraction, ...]
type Scores = tuple[tuple[Key, Row], ...]
type Summary = tuple[str, tuple[int, ...], int, int, Fraction, Fraction]


def bits(q: Fraction) -> int:
    """Round one final rational once, preserving its binary64 encoding."""
    return int.from_bytes(struct.pack(">d", float(q)), "big")


def measure(panel: Panel) -> tuple[int, list[tuple[Key, list[int]]]]:
    """Share group means and symmetric products while retaining every ordered use."""
    # The same typed expression drives the one-comparison and batched paths.
    from .compiled_restart import restart_metric

    matrix = np.frombuffer(b"".join(panel.bits), "<f4").reshape(
        len(panel.bits), len(panel.genes)
    )
    fields, denominator, rows = compiler.evaluate_groups(
        restart_metric,
        matrix,
        axis=panel.genes,
        roles=ROLES,
        selections=(groups for _, groups in panel.entries),
    )
    if fields != FIELDS:
        raise ValueError("unexpected ordered metric fields")
    return denominator, [
        (key, row) for (key, _), row in zip(panel.entries, rows, strict=True)
    ]


def decode(raw: bytes) -> Scores:
    """Preserve keys, field order and exact denominators across the process boundary."""

    def integer(value: object) -> int:
        # The Python worker emits JSON integers. Lean uses decimal strings.
        if type(value) is int:
            return value
        if type(value) is str and str(int(value)) == value:
            return int(value)
        raise ValueError("expected an exact integer")

    denominator, rows = json.loads(raw)
    d = integer(denominator)
    if (
        d <= 0
        or not rows
        or any(
            len(key) != 4
            or any(type(i) is not int for i in key)
            or len(row) != len(FIELDS)
            for key, row in rows
        )
    ):
        raise ValueError("invalid restart results")
    return tuple(
        (tuple(key), tuple(Fraction(integer(v), d) for v in row)) for key, row in rows
    )


def evaluate(inputs: Path, panel: Panel, checker: Path, owner: str) -> Scores:
    """Run two processes with distinct arithmetic and independently reconstructed groups."""
    raw = np.frombuffer(b"".join(panel.bits), "<u4").reshape(len(panel.bits), -1)
    request = canonical([panel.labels, [raw.tolist(), panel.pairs]])
    with subprocess.Popen(
        [sys.executable, "-m", __spec__.name, str(inputs), owner],
        stdout=subprocess.PIPE,
    ) as child:
        try:
            result = subprocess.run(
                [checker], input=request, capture_output=True, timeout=120, check=True
            )
            measured, _ = child.communicate(timeout=120)
        finally:
            if child.poll() is None:
                child.kill()
        if child.returncode or not measured:
            raise RuntimeError("measurement worker failed")
    token, payload = measured.split(b"\n", 1)
    scores = decode(payload)
    if (
        token.decode() != owner
        or tuple(k for k, _ in scores) != tuple(k for k, _ in panel.entries)
        or scores != decode(result.stdout)
    ):
        raise ValueError("worker identity, key or exact field disagreement")
    return scores


def summarize(scores: Scores) -> tuple[Summary, ...]:
    """Preserve complete eligibility, including ties and rows absent from the chart."""
    pairs = tuple(dict.fromkeys(k[:2] for k, _ in scores))
    names = [
        "overall",
        *(f"{a}/{b}" for a, b in pairs),
        *(f"omit {i}" for i in range(1, 13)),
    ]
    buckets: dict[str, list[int]] = {name: [] for name in names}
    for i, ((a, b, r, s), _) in enumerate(scores):
        buckets["overall"].append(i)
        buckets[f"{a}/{b}"].append(i)
        for omit in range(1, 13):
            if omit not in (r, s):
                buckets[f"omit {omit}"].append(i)
    out = []
    for name, ix in buckets.items():
        xs = [scores[i][1][-1] for i in ix]
        n = len(ix)
        mean = sum(xs, Fraction()) / n
        variance = sum((q * q for q in xs), Fraction()) / n - mean * mean
        out.append(
            (
                name,
                tuple(ix),
                sum(q < 0 for q in xs),
                xs.count(Fraction()),
                mean,
                variance,
            )
        )
    return tuple(out)


def projections(scores: Scores, entries: tuple[Entry, ...]) -> dict[str, bytes]:
    """Reconstruct both archived serializations from measured values and original indices."""
    exact = bytearray()
    worker = bytearray()
    for (key, fields), (source, groups) in zip(scores, entries, strict=True):
        if key != source or len(fields) != len(FIELDS):
            raise ValueError("different original position or field count")
        words = [f"{bits(q):016x}" for q in fields]
        sign = (fields[-1] > 0) - (fields[-1] < 0)
        # The reference retains the loss from subtracting two rounded means
        # separately. It always classifies by the exact gap.
        rounded = struct.pack(">d", float(fields[4]) - float(fields[5])).hex()
        exact.extend(
            canonical(
                (key, groups, FIELDS, list(map(str, fields)), words, sign, rounded)
            )
            + b"\n"
        )
        worker.extend(canonical((key, words, sign)) + b"\n")
    if digest(bytes(exact)) != REFERENCE or digest(bytes(worker)) != WORKER:
        raise ValueError("archived comparison bytes changed")
    return {"reference.jsonl": bytes(exact), "measurement.records.jsonl": bytes(worker)}


def compare(
    scores: Scores, groups: tuple[Summary, ...], archive: Path, inputs: Path
) -> dict[str, Any]:
    """Compare every integer field, sign, rank, group mask and statistic to packed evidence."""
    raw = archive.read_bytes()
    if digest(raw) != ARCHIVE:
        raise ValueError("unknown packed baseline")
    start = 4 + struct.unpack_from("<I", raw)[0]
    identity, _, _, scale, width = json.loads(raw[4:start])
    manifest, nbytes = json.JSONDecoder().raw_decode(raw[start:].decode("latin1"))
    if (
        digest(raw[start : start + nbytes]) != identity
        or manifest["panel"] != FIT_PANEL
        or tuple(manifest["fields"]) != FIELDS
        or manifest["groups"] != [g[0] for g in groups]
        or manifest["keys"] != [list(k) for k, _ in scores]
    ):
        raise ValueError("different comparison inventory")
    n, g, d = len(scores), len(groups), int(scale)
    mask = np.zeros((g - 1, n), np.bool_)
    for i, group in enumerate(groups[1:]):
        mask[i, list(group[1])] = True
    if digest(np.packbits(mask, axis=1).tobytes()) != manifest["inclusion_sha256"]:
        raise ValueError("different diagnostic membership")
    pos = start + nbytes

    def take(size: int) -> int:
        nonlocal pos
        pos += size
        return int.from_bytes(raw[pos - size : pos], "little", signed=True)

    for _, row in scores:
        for q in row:
            if q * d != take(8 * width):
                raise ValueError("exact field mismatch")
    gaps = [row[-1] for _, row in scores]
    if [take(1) for _ in gaps] != [(q > 0) - (q < 0) for q in gaps]:
        raise ValueError("sign mismatch")
    if [take(8) for _ in gaps] != sorted(range(n), key=gaps.__getitem__):
        raise ValueError("rank mismatch")
    for _, ix, neg, ties, _, _ in groups:
        if (take(8), take(8), take(8)) != (len(ix), neg, ties):
            raise ValueError("count mismatch")
    for _, ix, _, _, mean, _ in groups:
        if mean * len(ix) * d != take(8 * (width + 1)):
            raise ValueError("group sum mismatch")
    for _, ix, _, _, _, var in groups:
        if var * (len(ix) * d) ** 2 != take(16 * (width + 1)):
            raise ValueError("group variance mismatch")
    if pos != len(raw):
        raise ValueError("incomplete comparison")
    with (inputs / COMPARISONS).open() as f:
        rows = list(csv.DictReader(f))
    changes = {
        name: sum(
            bits(qs[i]) != bits(Fraction(old[name]))
            for (_, qs), old in zip(scores, rows, strict=True)
        )
        for i, name in enumerate(FIELDS)
    }
    worst = {}
    for i, name in enumerate(FIELDS):
        differences = [
            abs(float(values[i]) - float(old[name]))
            for (_, values), old in zip(scores, rows, strict=True)
        ]
        index = max(range(len(differences)), key=differences.__getitem__)
        worst[name] = {"key": list(scores[index][0]), "maximum": differences[index]}
    return {
        "reference": REFERENCE,
        "worker": WORKER,
        "csv_worst": worst,
        "archive": ARCHIVE,
        "comparisons": n,
        "fields": n * len(FIELDS),
        "groups": g,
        "signs": n,
        "ranks": n,
        "exact_mismatches": 0,
        "csv_word_differences": changes,
        "csv_sign_differences": sum(
            (q < 0) != (float(row[FIELDS[-1]]) < 0)
            for q, row in zip(gaps, rows, strict=True)
        ),
    }


if __name__ == "__main__":
    source = recover_panel(Path(sys.argv[1]))
    if source.fingerprint() != FIT_PANEL:
        raise ValueError("untrusted comparison panel")
    print(sys.argv[2])
    print(canonical(measure(source)).decode())
