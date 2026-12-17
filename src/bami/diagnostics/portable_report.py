"""Regenerate the paper tables from exact, independently checked CPU records."""

from __future__ import annotations

import csv
import io
import json
import struct
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction as Q
from pathlib import Path
from statistics import median
from typing import Any

from viper._portable_summary import summarize

from bami.diagnostics import portable_comparison as c
from bami.diagnostics import portable_panel as p
from bami.diagnostics import portable_selection as source

type Row = list[Any]
type Table = list[c.Record]
type Tables = dict[str, Table]
type Group = tuple[str, list[int]]
VIEWS = (("all", -10, 36, 100), ("near_zero", -10, 10, 200))
FIELD = p.FIELDS[-1]


def _float(bits: int) -> float:
    return struct.unpack(">d", bits.to_bytes(8, "big"))[0]


def _ids(members: list[int]) -> str:
    return " ".join(str(i + 1) for i in members)


def _groups(rows: list[Row]) -> list[Group]:
    pairs: dict[tuple[int, int], list[int]] = {}
    for i, row in enumerate(rows):
        pairs.setdefault(tuple(row[0][:2]), []).append(i)
    return [
        ("panel", list(range(len(rows)))),
        *((f"{a}/{b}", idx) for (a, b), idx in pairs.items()),
        *(
            (str(r), [i for i, row in enumerate(rows) if r not in row[0][2:]])
            for r in range(1, 13)
        ),
    ]


def _summary(name: str, indices: list[int], gaps: list[Q]) -> c.Record:
    q = [gaps[i] for i in indices]
    n = len(q)
    k = sum(x < 0 for x in q)
    return {
        "group": name,
        "n": n,
        "same": sum(x > 0 for x in q),
        "reversals": k,
        "ties": q.count(Q()),
        "fraction": str(Q(k, n)),
        "percent": 100 * float(Q(k, n)),
        "mean": str(sum(q, Q()) / n),
        "mean_display": float(sum(q, Q()) / n),
        "field": FIELD,
        "record_ids": _ids(indices),
    }


def _bins(gaps: list[Q]) -> Table:
    ans = []
    for view, lo, hi, scale in VIEWS:
        buckets = {j: [] for j in range(lo, hi)}
        for i, q in enumerate(gaps):
            # Exact floor also puts negative fractional values on the correct side.
            k = (q * scale) // 1
            if k in buckets:
                buckets[k].append(i)
            elif view == "all":
                raise ValueError("gap outside histogram")
        for j, ids in buckets.items():
            ans.append(
                {
                    "view": view,
                    "lower": j / scale,
                    "upper": (j + 1) / scale,
                    "n": len(ids),
                    "field": FIELD,
                    "record_ids": _ids(ids),
                }
            )
    return ans


def _differences(rows: list[Row], data: Path) -> Table:
    raw = (data / source.COMPARISONS).read_bytes()
    if source.digest(raw) != source.PINS[source.COMPARISONS]:
        raise ValueError("archived comparisons changed")
    archive = list(csv.DictReader(io.StringIO(raw.decode())))
    result = []
    for j, name in enumerate(p.FIELDS):
        delta = []
        changes = []
        for i, (r, old) in enumerate(zip(rows, archive, strict=True)):
            if [int(v) for v in list(old.values())[:8]] != [*r[0], *map(len, r[1])]:
                raise ValueError("archive row")
            if (
                j == 6
                and old["higher_score"] != {1: "same", -1: "swapped", 0: "tie"}[r[5]]
            ):
                raise ValueError(f"archived decision differs at {r[0]}")
            word = int(r[4][j], 16)
            x = float(old[name])
            delta.append(abs(_float(word) - x))
            if p.word(x) != word:
                changes.append(i)
        worst = delta.index(max(delta))
        result.append(
            {
                "field": name,
                "changed": len(changes),
                "max_absolute_difference": max(delta),
                "worst_key": "/".join(map(str, rows[worst][0])),
                "worst_record": worst + 1,
                "archived": archive[worst][name],
                "recomputed": _float(int(rows[worst][4][j], 16)),
                "changed_ids": _ids(changes),
            }
        )
    return result


def _expand(i: int, row: Row) -> c.Record:
    key, groups, names, values, bits, sign, shortcut = row
    result: c.Record = {"id": i + 1, "a": key[0], "b": key[1], "r": key[2], "s": key[3]}
    for role, ids in zip(source.ROLES, groups, strict=True):
        result["n_" + role] = len(ids)
        result["rows_" + role] = " ".join(map(str, ids))
    for name, q, w in zip(names, values, bits, strict=True):
        result[name] = float(Q(q))
        result[name + "_exact"] = q
        result[name + "_bits"] = "0x" + w
    result.update(
        decision={-1: "swap", 0: "tie", 1: "same"}[sign],
        shortcut_bits="0x" + shortcut,
        source_line=i + 1,
        guarantee=c.STATUS,
    )
    return result


def derive(rows: list[Row], centers: list[Row], data: Path) -> Tables:
    """Give every plot its own ordered membership and every point its source line."""
    gaps = [Q(row[3][6]) for row in rows]
    groups = _groups(rows)
    global_row, *rest = (_summary(name, ids, gaps) for name, ids in groups)
    pairs, holdout = rest[:-12], rest[-12:]
    center_rows = [
        {
            "a": a,
            "b": b,
            "cosine": _float(bits),
            "bits": f"0x{bits:016x}",
            "source_index": i,
        }
        for i, (a, b, bits) in enumerate(centers)
    ]
    lookup = {(r["a"], r["b"]): r for r in center_rows}
    if len(lookup) != 171 or len(pairs) != 51:
        raise ValueError("wrong group inventory")
    for pair in pairs:
        a, b = map(int, pair["group"].split("/"))
        pair.update(
            a=a,
            b=b,
            center_cosine=lookup[a, b]["cosine"],
            center_index=lookup[a, b]["source_index"],
        )
    for mode in ("count", "rate"):

        def rank(r: c.Record, by: str = mode) -> tuple[Q, Q, int, int]:
            f, k = Q(r["fraction"]), Q(r["reversals"])
            return (
                (-k, -f, r["a"], r["b"]) if by == "count" else (-f, -k, r["a"], r["b"])
            )

        for i, r in enumerate(sorted(pairs, key=rank)):
            r["rank_by_" + mode] = i + 1
    for omitted in holdout:
        omitted.update(
            delta_pp=omitted["percent"] - global_row["percent"],
            excluded_ids=_ids(
                [i for i, r in enumerate(rows) if int(omitted["group"]) in r[0][2:]]
            ),
        )
    # The full 51 by 12 cross-tab distinguishes a concentrated reversal from a pooled shift.
    cross = []
    for name, ids in groups[1:-12]:
        for r in range(1, 13):
            cross.append(
                {
                    "omit": r,
                    **_summary(name, [i for i in ids if r not in rows[i][0][2:]], gaps),
                }
            )
    global_row.update(
        equal_pair_fraction=str(
            sum((Q(pair["fraction"]) for pair in pairs), Q()) / len(pairs)
        ),
        median=str(median(gaps)),
        minimum=str(min(gaps)),
        maximum=str(max(gaps)),
        closest_record=min(range(len(gaps)), key=lambda i: abs(gaps[i])) + 1,
        changed_shortcuts=sum(r[4][6] != r[6] for r in rows),
        pairs_with_reversals=sum(r["reversals"] > 0 for r in pairs),
    )
    return {
        "panel": [global_row],
        "comparisons": [_expand(i, r) for i, r in enumerate(rows)],
        "pairs": pairs,
        "omit_one": holdout,
        "pair_omit_one": cross,
        "bins": _bins(gaps),
        "centers": center_rows,
        "archive_check": _differences(rows, data),
    }


def check_groups(tables: Tables, rows: list[Row], checker: Path) -> None:
    """Rebuild filters directly on keys, then check the 64 main summaries in Lean."""

    def audit(item: tuple[str, c.Record]) -> None:
        kind, row = item
        group = row["group"]
        selected = []
        for i, (key, _, _, vals, *_) in enumerate(rows):
            keep = (
                kind == "panel"
                or (kind == "pairs" and group == f"{key[0]}/{key[1]}")
                or (
                    kind == "omit_one" and key[2] != int(group) and key[3] != int(group)
                )
            )
            if keep or kind == "omit_one":
                selected.append((i, keep, Q(vals[-1])))
        stats = summarize([(yes, x) for _, yes, x in selected], checker)
        if (
            stats.mean != Q(row["mean"])
            or stats.reversal_fraction != Q(row["fraction"])
            or stats.ties != row["ties"]
            or stats.denominator != row["n"]
            or _ids([i for i, yes, _ in selected if yes]) != row["record_ids"]
        ):
            raise ValueError("summary mismatch")

    with ThreadPoolExecutor(4) as pool:
        list(
            pool.map(
                audit,
                [
                    (key, g)
                    for key in ("panel", "pairs", "omit_one")
                    for g in tables[key]
                ],
            )
        )


def validate(tables: Tables, rows: list[Row], centers: list[Row], data: Path) -> None:
    """Reconstruct each table from the independent oracle and check explicit intervals."""
    reference = derive(rows, centers, data)
    if tuple(tables) != tuple(reference):
        raise ValueError("different table inventory")
    for name, series in reference.items():
        checked_series(series, tables[name])
    gaps = [Q(r[3][-1]) for r in rows]
    for bucket in tables["bins"]:
        lo, hi = Q(str(bucket["lower"])), Q(str(bucket["upper"]))
        ids = [i for i, q in enumerate(gaps) if lo <= q < hi]
        if len(ids) != bucket["n"] or _ids(ids) != bucket["record_ids"]:
            raise ValueError("wrong interval")
    for g in tables["pair_omit_one"]:
        a, b = map(int, g["group"].split("/"))
        ids = [
            i
            for i, r in enumerate(rows)
            if r[0][:2] == [a, b] and g["omit"] not in r[0][2:]
        ]
        if (
            _ids(ids) != g["record_ids"]
            or len(ids) != g["n"]
            or sum(gaps[i] < 0 for i in ids) != g["reversals"]
            or sum((gaps[i] for i in ids), Q()) != Q(g["mean"]) * len(ids)
        ):
            raise ValueError("wrong omission")


def checked_series(request: Table, proposed: Table) -> Table:
    """Preserve every field label and address, including equal native observations."""
    if source.canonical(request) != source.canonical(proposed):
        raise ValueError("series projections changed")
    return proposed


def _csv(rows: Table) -> bytes:
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode()


def build(
    data: Path, records: Path, digest: str, checker: Path, probe: Path, dest: Path
) -> None:
    """Read retained CPU results, certify summaries, then write deterministic tables."""
    result = c.reopen(data, records, digest, checker, probe)
    tables = derive(result["rows"], result["centers"], data)
    raw = (records / "reference.jsonl").read_bytes()
    if source.digest(raw) != c.ORACLE:
        raise ValueError("reference changed")
    oracle = [json.loads(line) for line in raw.splitlines()]
    validate(tables, oracle, result["centers"], data)
    check_groups(tables, oracle, checker)
    dest.mkdir(parents=True, exist_ok=False)
    outputs = {name + ".csv": _csv(table) for name, table in tables.items()}
    for name, buf in outputs.items():
        (dest / name).write_bytes(buf)
    meta = {
        "status": c.STATUS,
        "receipt": digest,
        "reference": c.ORACLE,
        "inputs": source.PINS,
        "selection": p.PANEL_ID,
        "checker": source.digest(checker.read_bytes()),
        "field_order": p.FIELDS,
        "field": FIELD,
        "intervals": "lower inclusive, upper exclusive",
        "lean_summaries": 64,
        "tables": {name: source.digest(buf) for name, buf in outputs.items()},
    }
    (dest / "manifest.json").write_bytes(source.canonical(meta) + b"\n")
