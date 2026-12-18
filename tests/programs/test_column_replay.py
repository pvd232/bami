"""Check the current grouped restart metric against the independent column route."""

import os
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
from viper import _portable_columns as columns
from viper import _portable_tree as tree
from viper._portable_types import Rational

from bami.diagnostics.restart_panel import recover_panel
from bami.diagnostics.restart_scores import FIELDS, measure
from bami.diagnostics.restart_scores import bits as encode


def _formulas() -> tuple[tree.Node, ...]:
    half = tree.Constant(value=Rational(numerator=1, denominator=2))
    a, b, c, d = (tree.ScalarInput(binding=k) for k in FIELDS[:4])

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
        for i, name in enumerate(FIELDS[:4])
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
            bits.view(np.uint64), np.asarray([encode(v) for v in exact], np.uint64)
        ):
            raise ValueError("binary64 disagreement")
        values.append(exact)
    signs = columns.prepare(nodes[-1], args, "sign").run()
    rank = columns.prepare(nodes[-1], args, "rank").run()
    if not isinstance(signs, np.ndarray) or not isinstance(rank, np.ndarray):
        raise TypeError("wrong decision representation")
    return list(zip(*values, strict=True)), signs, rank


def test_stable_exact_fields() -> None:
    """Put large neighboring products in one binary64 bin and preserve the gap."""
    x = 2**110
    rows, signs, order = _evaluate(
        np.array(
            [[x + 1, x, x, x], [x, x, x, x + 1], [x, x, x, x], [x + 1, x, x, x]], object
        ),
        x,
    )
    assert signs.tolist() == [1, -1, 0, 1]
    assert order.tolist() == [1, 2, 0, 3]
    assert rows[0][-1] == Fraction(1, 2 * x) and rows[0][4] - rows[0][5] == rows[0][-1]
    assert float(rows[0][4]) == float(rows[0][5])
    with pytest.raises(ValueError, match="four original"):
        _evaluate(np.ones((3, 3)), 1)


def test_frozen_panel_columns() -> None:
    """Check all seven fields, binary64 rounding, signs and stable ranks."""
    panel = recover_panel(Path(os.environ["BAMI_PORTABLE_INPUTS"]))
    denominator, rows = measure(panel)
    products = np.asarray([row[:4] for _, row in rows], dtype=object)
    values, signs, order = _evaluate(products, denominator)
    assert len(values) == len(rows) == 1978
    assert values == [tuple(Fraction(n, denominator) for n in row) for _, row in rows]
    gaps = [row[-1] for row in values]
    assert list(order) == sorted(range(len(gaps)), key=gaps.__getitem__)
    assert list(signs) == [(v > 0) - (v < 0) for v in gaps]
    assert (signs < 0).sum() == 41
