"""Re-evaluate the frozen BAMI panel with the candidate VIPER CPU compiler.

This supplementary diagnostic uses the original provisional receipt as a
control. Each fresh worker derives its own source selections and dot schedule.
"""

import json
import os
import secrets
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from itertools import groupby
from multiprocessing import get_context
from pathlib import Path
from typing import Any

import numpy as np
from viper import _portable_columns as columns
from viper import _portable_radix as radix
from viper import _portable_tree as tree
from viper._portable_sharing import Scope
from viper._portable_types import Rational
from viper.references import FileIdentity

from bami.diagnostics import portable_comparison as comparison
from bami.diagnostics import portable_panel as panel
from bami.diagnostics import portable_selection as source


def _formulas() -> tuple[tree.Node, ...]:
    half = tree.Constant(value=Rational(numerator=1, denominator=2))
    a, b, c, d = (tree.ScalarInput(binding=k) for k in panel.FIELDS[:4])

    def mean(left: tree.Node, right: tree.Node) -> tree.Node:
        total = tree.Binary(op="add", left=left, right=right)
        return tree.Binary(op="mul", left=total, right=half)

    same = mean(a, b)
    swapped = mean(c, d)
    gap = tree.Binary(op="sub", left=same, right=swapped)
    return a, b, c, d, same, swapped, gap


def _evaluate(
    products: np.ndarray, denominator: int
) -> tuple[list[tuple[Fraction, ...]], np.ndarray, np.ndarray]:
    """Materialize all seven exact fields and check each independently rounded word."""
    if products.ndim != 2 or products.shape[1] != 4:
        raise ValueError("four original products required")
    args = {
        name: columns.Column(products[:, i], denominator)
        for i, name in enumerate(panel.FIELDS[:4])
    }
    values = []
    nodes = _formulas()
    for expr in nodes:
        value = columns.prepare(expr, args, "exact").run()
        bits = columns.prepare(expr, args, "binary64").run()
        if not isinstance(value, columns.Exact) or not isinstance(bits, np.ndarray):
            raise TypeError("wrong output representation")
        exact = value.fractions()
        if not np.array_equal(
            bits.view(np.uint64), np.asarray([panel.word(v) for v in exact], np.uint64)
        ):
            raise ValueError("binary64 disagreement")
        values.append(exact)
    signs = columns.prepare(nodes[-1], args, "sign").run()
    rank = columns.prepare(nodes[-1], args, "rank").run()
    if not isinstance(signs, np.ndarray) or not isinstance(rank, np.ndarray):
        raise TypeError("wrong decision representation")
    return list(zip(*values, strict=True)), signs, rank


def _control(
    raw: np.ndarray,
    work: panel._Batch,
    addresses: np.ndarray,
    signs: np.ndarray,
    rank: np.ndarray,
) -> dict[str, dict[str, int]]:
    """Report decision differences for vectorized mean and Gram operations."""
    ans: dict[str, dict[str, int]] = {}

    def mean_rows(kind: type) -> np.ndarray:
        return np.stack(
            [
                raw[list(group)].mean(axis=0, dtype=kind)
                for group, other in work.vectors
                if other is None
            ]
        )

    f32, f64 = mean_rows(np.float32), mean_rows(np.float64)
    cast = f64.astype(np.float32)
    controls = {
        "float32": f32,
        "float32_fortran": np.asfortranarray(f32),
        "float64_mean_to_float32": cast,
        "float64_mean_to_float32_fortran": np.asfortranarray(cast),
        "float64": f64,
    }
    for key, means in controls.items():
        gram = means @ means.T
        products = gram[tuple(np.array(list(work.edges)).T)]
        a, b, c, d = products[addresses].T
        gaps = ((a + b) - (c + d)) * means.dtype.type(0.5)
        order = np.argsort(gaps, kind="stable")
        ans[key] = {
            "sign_differences": int(np.count_nonzero(np.sign(gaps) != signs)),
            "rank_positions_changed": int(np.count_nonzero(order != rank)),
        }
    return ans


def _worker(
    data: Path, checker: Path, identity: FileIdentity, scope: Scope
) -> comparison.Record:
    fit = source.recover_panel(data)
    if fit.fingerprint() != panel.PANEL_ID or scope.workload != panel.PANEL_ID:
        raise ValueError("different restart panel")
    raw = (data / source.FIT).read_bytes()
    inventory = source.canonical(json.loads(source.producer(data, raw)[1])["inventory"])
    graph = panel._full_graph(fit, raw, checker, identity, scope, inventory)
    full = panel._Batch(7)
    groups = groupby(graph.uses, key=lambda u: u.address.field // 7)
    for (i, uses), (j, (_, members)) in zip(
        groups, enumerate(fit.entries), strict=True
    ):
        if i != j:
            raise ValueError("out-of-order graph")
        full.add(tuple(uses), members)
    if (len(graph.roots), len(full.vectors), len(full.edges)) != (13846, 145, 4639):
        raise ValueError("unexpected inventory")
    matrix = np.frombuffer(b"".join(fit.bits), "<f4").reshape(360, -1)
    batch = radix.prepare32(
        matrix, tuple(full.vectors), np.asarray(list(full.edges), np.int64)
    )
    indices = []
    for i, step in enumerate(full.steps):
        names = tuple(a.name for a, _ in step.program.roots)
        if names != tuple(f"c{i}_{k}" for k in panel.FIELDS):
            raise ValueError("field order")
        indices.append([step.products[k] for _, k in step.program.roots[:4]])
    addresses = np.asarray(indices, np.int64)
    products = np.asarray(tuple(batch.numerators()), dtype=object)[addresses]
    values, signs, order = _evaluate(products, batch.denominator)
    rows = b"".join(
        source.canonical(panel._wire(entry, row)) + b"\n"
        for entry, row in zip(fit.entries, values, strict=True)
    )
    gaps = [row[-1] for row in values]
    if source.digest(rows) != comparison.ORACLE:
        raise ValueError("independent oracle mismatch")
    if list(order) != sorted(range(len(gaps)), key=gaps.__getitem__) or list(signs) != [
        (g > 0) - (g < 0) for g in gaps
    ]:
        raise ValueError("decision mismatch")
    return {
        "pid": os.getpid(),
        "scope": vars(scope),
        "oracle": source.digest(rows),
        "counts": [int(np.count_nonzero(signs == v)) for v in (1, -1, 0)],
        "rank": source.digest(source.canonical(order.tolist())),
        "products": len(full.edges),
        "fields": len(graph.roots),
        "layout": batch.decision.selected.mode,
        "controls": _control(matrix, full, addresses, signs, order),
    }


def _compare(scopes: tuple[Scope, ...], results: list[comparison.Record]) -> None:
    """Check returned worker ownership before comparing numerical evidence."""
    if len(results) != 2 or len(scopes) != 2 or len({r["pid"] for r in results}) != 2:
        raise ValueError("expected independent processes")
    if len({s.owner for s in scopes}) != 2 or len({s.execution for s in scopes}) != 2:
        raise ValueError("worker identity collision")
    for s, r, role in zip(scopes, results, comparison.ROLES, strict=True):
        if (
            s.purpose != role
            or r["scope"] != vars(s)
            or r["oracle"] != comparison.ORACLE
        ):
            raise ValueError("foreign replay")

    def payload(r: comparison.Record) -> bytes:
        return source.canonical(
            {k: v for k, v in r.items() if k not in ("scope", "pid")}
        )

    if payload(results[0]) != payload(results[1]):
        raise ValueError("worker disagreement")


def _reference(rows: list[list[Any]], result: comparison.Record) -> None:
    """Reconstruct counts and stable ordering from the independent receipt."""
    gaps = [Fraction(str(tuple(row[3])[-1])) for row in rows]
    ids = sorted(range(len(gaps)), key=gaps.__getitem__)
    counts = [sum((v > 0) - (v < 0) == s for v in gaps) for s in (1, -1, 0)]
    if (
        result["rank"] != source.digest(source.canonical(ids))
        or result["counts"] != counts
        or result["fields"] != len(rows) * len(panel.FIELDS)
        or result["products"] != 4639
    ):
        raise ValueError("reference disagreement")


def replay(
    data: Path, records: Path, receipt: str, checker: Path, probe: Path
) -> comparison.Record:
    """Reopen the saved comparison, then independently replay the typed formulas."""
    original = comparison.reopen(data, records, receipt, checker, probe)
    identity = FileIdentity.from_bytes(checker.read_bytes())
    if original["scope"]["workload"] != comparison._work(identity):
        raise ValueError("checker changed after reopen")
    token = secrets.token_hex(32)
    scopes = tuple(
        Scope(secrets.token_hex(16), panel.PANEL_ID, token, role, secrets.token_hex(16))
        for role in comparison.ROLES
    )
    with ProcessPoolExecutor(
        max_workers=2, mp_context=get_context("spawn"), max_tasks_per_child=1
    ) as pool:
        jobs = [pool.submit(_worker, data, checker, identity, s) for s in scopes]
        results = [job.result() for job in jobs]
    _compare(scopes, results)
    _reference(original["rows"], results[0])
    return {
        "status": comparison.STATUS,
        "receipt": receipt,
        "checker": identity.sha256,
        "workers": results,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "records", "checker", "probe"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--receipt", required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            replay(args.data, args.records, args.receipt, args.checker, args.probe),
            indent=2,
        )
    )
