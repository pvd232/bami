"""Run the original and automatically selected programs on one pinned CPU panel."""

from __future__ import annotations

import io
import json
import os
import struct
from collections import Counter
from dataclasses import asdict, dataclass
from fractions import Fraction
from itertools import batched, combinations, groupby
from pathlib import Path

import numpy as np
from viper import _portable_bank as bank
from viper import _portable_expression as ex
from viper import _portable_planning as planning
from viper import _portable_radix as radix
from viper import _portable_sharing as cs
from viper import diagnostics, portable
from viper._entity_probe import Probe
from viper._entity_resolution import packed_source
from viper._portable_plan import Formula
from viper._portable_projection import Pin, Selection
from viper.references import FileIdentity

from bami.diagnostics import portable_selection as source
from bami.diagnostics import saved_fit as fit
from bami.diagnostics.checker import PINS as PROBES
from bami.diagnostics.portable_cosine import _propose

FIELDS = (
    "a_r_a_s",
    "b_r_b_s",
    "a_r_b_s",
    "b_r_a_s",
    "same",
    "swapped",
    "same_minus_swapped",
)
PANEL_ID = "2a5e2e0f017385bc39a9a3b5fa762c91b2a403cfb1732e2e8a1de4e63417efa2"
type Group = tuple[int, ...]
type Vector = tuple[Group, Group | None]


def word(q: Fraction | float) -> int:
    """Round once to the nearest binary64 and retain every bit."""
    return int.from_bytes(struct.pack(">d", float(q)), "big")


def _source() -> diagnostics.EntitySource:
    return diagnostics.source(
        fit.ROOT,
        run_root=fit.RUN_ROOT,
        run=fit.RUN,
        attempt=1,
        stage=fit.STAGE,
        output=fit.OUTPUT,
        declaration=fit.BANK,
        identity=fit.FIT,
    )


def centers(raw: bytes) -> list[tuple[int, int, int]]:
    """Calculate all unordered center pairs in producer order."""
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        labels = archive["retained_cluster_ids"].tolist()
        weights = [row.tobytes() for row in archive["programs"]]
    if len(labels) != 19 or len(set(labels)) != 19 or len(weights) != 19:
        raise ValueError("center inventory")
    return [
        (labels[i], labels[j], word(_propose(weights[i], weights[j])))
        for i, j in combinations(range(len(labels)), 2)
    ]


def verify_centers(
    raw: bytes,
    probe: Path,
    left: list[tuple[int, int, int]],
    right: list[tuple[int, int, int]],
) -> None:
    """Give the pinned cosine checker both returned words and the source table."""
    import platform

    claims = bytearray()
    for (i, j), a, b in zip(combinations(range(19), 2), left, right, strict=True):
        if a[:2] != b[:2]:
            raise ValueError("center pair mismatch")
        claims.extend(struct.pack("<IIIIIQQ", a[0], i, a[1], j, 0, a[2], b[2]))
    with Probe(probe, PROBES[platform.system(), platform.machine()]) as checked:
        checked.portable(packed_source(_source(), raw), bytes(claims), 171)


def _full_graph(
    panel: source.Panel,
    raw: bytes,
    checker: Path,
    identity: FileIdentity,
    scope: cs.Scope,
    inventory: bytes,
) -> cs.Graph:
    # The whole bank and every query are local to this worker.
    pin = Pin.from_producer(
        _source(),
        FileIdentity.from_bytes(inventory),
        checker=checker,
        expected_checker=identity,
        interpretation="tensor-v1",
        axis_field="gene_ids",
        label_field=source.ASSIGNMENTS,
        value_field=source.TENSOR,
        axis=panel.genes,
        shape=(12, 30, len(panel.genes)),
        labels_sha256=source.digest(np.asarray(panel.labels, "<i4").tobytes()),
        values_sha256=source.digest(b"".join(panel.bits)),
    )
    root, disclose = bank.issue(pin, raw)
    bindings: dict[str, Selection] = {}
    means: dict[Group, ex.VectorExpr] = {}

    def mean(group: Group):
        if group not in means:
            name = f"v{len(means)}"
            bindings[name] = Selection(
                restart=group[0] // 30, keys=(panel.labels[group[0]],)
            )
            means[group] = portable.mean(name, panel.genes, tuple(range(len(group))))
        return means[group]

    half = portable.Rational(numerator=1, denominator=2)
    fields = []
    for ordinal, (_, (ar, br, ass, bs)) in enumerate(panel.entries):
        # Bind roles in expression traversal order, then request all seven fields.
        a, c, b, d = mean(ar), mean(ass), mean(br), mean(bs)
        ac, bd, ad, bc = (
            portable.dot(a, c),
            portable.dot(b, d),
            portable.dot(a, d),
            portable.dot(b, c),
        )
        same = portable.scale(half, portable.add(ac, bd))
        swap = portable.scale(half, portable.add(ad, bc))
        exprs = (ac, bd, ad, bc, same, swap, portable.sub(same, swap))
        fields.extend(
            Formula(name=f"c{ordinal}_{name}", expression=x)
            for name, x in zip(FIELDS, exprs, strict=True)
        )
    packet = disclose(tuple(bindings.values()))
    demand = bank.Demand(0, pin.pin, root, tuple(fields), tuple(bindings.items()))
    return cs.discover_bank(scope, (demand,), ("panel",), (packet,))


@dataclass
class _Step:
    """A checked program and the dot slots it actually requests."""

    program: planning.Program
    products: dict[int, int]


class _Batch:
    """Collect dot work across comparisons after choosing each complete program."""

    def __init__(self, width: int):
        self.width = width
        self.vectors: dict[Vector, int] = {}
        self.edges: dict[tuple[int, int], int] = {}
        self.steps: list[_Step] = []
        self.decisions: list[tuple[tuple[int, ...], int, tuple[int, ...]]] = []

    def add(self, uses: tuple[cs.Use, ...], expected: tuple[Group, ...]) -> None:
        """Rebuild the selected subgraph using the verified original occurrences."""
        graph = cs._intern(uses, True, hash)
        choice = planning.choose(graph, planning.Prices())
        winner = choice.options[choice.winner]
        program = planning.lower(graph, winner.factors)
        if program != winner.program or len(program.roots) != self.width:
            raise ValueError("derivation or output mismatch")
        vectors: dict[int, Vector] = {}
        products = {}
        for k, step in enumerate(program.nodes):
            if isinstance(step, planning.Guard):
                if not all(j in vectors for j in step.children[:-1]):
                    raise ValueError("missing operand check")
                continue
            tag = step.op.tag
            if tag == "mean" and step.op.source is not None:
                group = tuple(m.restart * 30 + m.column for m in step.op.source.members)
                if group not in expected:
                    raise ValueError("unauthorized source rows")
                vectors[k] = group, None
            elif tag == "vsub":
                x, y = (vectors[j] for j in step.children)
                if x[1] is not None or y[1] is not None:
                    raise ValueError("nested difference")
                vectors[k] = x[0], y[0]
            elif tag == "dot":
                a, b = (
                    self.vectors.setdefault(vectors[j], len(self.vectors))
                    for j in step.children
                )
                products[k] = self.edges.setdefault((a, b), len(self.edges))
            elif tag not in ("scale", "add", "sub"):
                raise ValueError("unexpected operation")
        if len(products) != (1 if self.width == 1 else 4):
            raise ValueError("unexpected dot count")
        self.steps.append(_Step(program, products))
        self.decisions.append((choice.costs, choice.winner, tuple(products.values())))

    def run(self, raw: np.ndarray):
        """Execute certified integer products, then replay each scalar instruction."""
        batch = radix.prepare32(
            raw,
            tuple(self.vectors),
            np.array(list(self.edges), dtype=np.int64),
            lanes=4,
        )
        dots = tuple(batch.values())
        if len(dots) != len(self.edges):
            raise ValueError("short batch")
        fields = []
        for step in self.steps:
            scalar: dict[int, Fraction] = {}
            for k, node in enumerate(step.program.nodes):
                if k in step.products:
                    scalar[k] = dots[step.products[k]]
                elif isinstance(node, planning.Guard):
                    scalar[k] = scalar[node.children[-1]]
                elif node.op.tag in ("scale", "sub", "add"):
                    value = cs.compute(node.op, tuple(scalar[j] for j in node.children))
                    if not isinstance(value, Fraction):
                        raise ValueError("unexpected vector")
                    scalar[k] = value
            fields.append(tuple(scalar[j] for _, j in step.program.roots))
        return tuple(fields), {
            "vectors": len(self.vectors),
            "products": len(dots),
            "layout": asdict(batch.decision.selected),
            "decisions": self.decisions,
            "inventory": source.digest(
                source.canonical([list(self.vectors), list(self.edges)])
            ),
        }


def _wire(entry: source.Entry, values: tuple[Fraction, ...]):
    key, groups = entry
    words = tuple(word(q) for q in values)
    shortcut = word(float(values[4]) - float(values[5]))
    return [
        key,
        groups,
        FIELDS,
        [str(q) for q in values],
        [f"{w:016x}" for w in words],
        (values[-1] > 0) - (values[-1] < 0),
        f"{shortcut:016x}",
    ]


def measure(data: Path, checker: Path, identity: FileIdentity, scope: cs.Scope):
    """Derive the two routes and compare against unrewritten rational arithmetic."""
    panel = source.recover_panel(data)
    if panel.fingerprint() != PANEL_ID:
        raise ValueError("wrong selection")
    raw = (data / source.FIT).read_bytes()
    inventory = source.canonical(json.loads(source.producer(data, raw)[1])["inventory"])
    graph = _full_graph(panel, raw, checker, identity, scope, inventory)
    full, gap = _Batch(7), _Batch(1)
    requests = groupby(graph.uses, key=lambda use: use.address.field // 7)
    for (_, items), (_, groups) in zip(requests, panel.entries, strict=True):
        uses = tuple(items)
        full.add(uses, groups)
        gap.add(tuple(u for u in uses if u.address.field % 7 == 6), groups)
    counts = Counter(node.op.tag for node in graph.nodes)
    if (counts["mean"], counts["dot"], sum(len(use.reads) for use in graph.uses)) != (
        145,
        4639,
        65850,
    ):
        raise ValueError("wrong work inventory")
    matrix = np.frombuffer(b"".join(panel.bits), "<f4").reshape(360, -1)
    selected, full_trace = full.run(matrix)
    single, gap_trace = gap.run(matrix)
    original = cs.original_values(graph)
    for i, (row, comparison, (score,)) in enumerate(
        zip(batched(original, 7, strict=True), selected, single, strict=True)
    ):
        if (
            tuple((a.name, v) for a, v in row)
            != tuple(
                (f"c{i}_{name}", v) for name, v in zip(FIELDS, comparison, strict=True)
            )
            or score != comparison[-1]
        ):
            raise ValueError(f"canonical mismatch at {panel.entries[i][0]}")
    return {
        "pid": os.getpid(),
        "scope": vars(scope),
        "route": "exact-cpu",
        "counts": counts,
        "full": full_trace,
        "gap": gap_trace,
        "centers": centers(raw),
        "rows": [
            _wire(key, values)
            for key, values in zip(panel.entries, selected, strict=True)
        ],
    }
