"""Pre-rewrite graph model and independent occurrence audit for the private panel."""

import json
import os
import struct
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from hashlib import sha256
from pathlib import Path as File
from typing import Literal

from bami.diagnostics.portable_selection import (
    Group,
    Key,
    recover_panel,
)
from bami.diagnostics.portable_selection import (
    Panel as Source,
)

type Groups = tuple[Group, ...]
type Record = tuple[Fraction, ...]
type Vector = tuple[int, ...]


def vectors(src: Source) -> tuple[Vector, ...]:
    """Represent finite binary32 coordinates in integer units of 2^-149."""

    def units(word: int) -> int:
        e = (word >> 23) & 255
        m = word & 0x7FFFFF
        return (-1 if word >> 31 else 1) * (m if e == 0 else (m | 1 << 23) << (e - 1))

    return tuple(tuple(map(units, struct.unpack("<2000I", row))) for row in src.bits)


def oracle(src: Source) -> tuple[Record, ...]:
    """Distribute each dot over original row pairs, independent of the graph."""
    rows = vectors(src)

    @cache
    def product(i: int, j: int) -> int:
        return sum(x * y for x, y in zip(rows[i], rows[j], strict=True))

    def dot(a: Group, b: Group) -> Fraction:
        return Fraction(
            sum(product(i, j) for i in a for j in b), len(a) * len(b) << 298
        )

    result = []
    for _, (a, b, c, d) in src.entries:
        x, y, z, w = dot(a, c), dot(b, d), dot(a, d), dot(b, c)
        same, swap = (x + y) / 2, (z + w) / 2
        result.append((x, y, z, w, same, swap, same - swap))
    return tuple(result)


type Control = Literal["expanded", "call", "pattern", "workload"]
type Action = Literal["resident", "retry", "spill", "restore"]
type Scope = tuple[int, ...]
type Leaf = tuple[Scope, Group]
type Dot = tuple[int, int]
type Root = tuple[int, ...]
type Path = tuple[Key, int, int, int, int, Group]
COUNTS: dict[Control, tuple[int, int]] = {
    "expanded": (47472, 23736),
    "call": (7912, 7912),
    "pattern": (1781, 6456),
    "workload": (145, 4639),
}
# Each tuple enumerates the two roles of one dot in field traversal order.
PAIRS = ((0, 2), (1, 3), (0, 3), (1, 2))
TREES = ((0,), (1,), (2,), (3,), (0, 1), (2, 3), (0, 1, 2, 3))


@dataclass(frozen=True)
class Graph:
    """Keep original call bindings separate from the tables of shared operations."""

    control: Control
    bindings: tuple[tuple[Key, Groups], ...]
    means: tuple[Leaf, ...]
    dots: tuple[Dot, ...]
    roots: tuple[Root, ...]


def build(src: Source, control: Control) -> Graph:
    """Intern means and products within the sharing boundary chosen by the caller."""
    if control not in COUNTS:
        raise ValueError("control")
    means: dict[Leaf, int] = {}
    dots: dict[Dot, int] = {}
    roots: list[Root] = []
    for key, groups in src.entries:
        for f, tree in enumerate(TREES):
            ids: list[int] = []
            for j, pair in enumerate(tree):

                def leaf(
                    role: int,
                    key: Key = key,
                    groups: Groups = groups,
                    f: int = f,
                    j: int = j,
                ) -> int:
                    scope = {
                        "expanded": (*key, f, j, role),
                        "call": key,
                        "pattern": tuple(map(len, groups)),
                        "workload": (),
                    }[control]
                    return means.setdefault((scope, groups[role]), len(means))

                i, k = PAIRS[pair]
                ids.append(dots.setdefault((leaf(i), leaf(k)), len(dots)))
            roots.append(tuple(ids))
    return Graph(control, src.entries, tuple(means), tuple(dots), tuple(roots))


def expected(groups: Groups) -> tuple[tuple[tuple[Group, Group], ...], ...]:
    """Expand each of the seven roots into its ordered source operands."""
    a, b, c, d = groups
    x, y, z, w = (a, c), (b, d), (a, d), (b, c)
    return ((x,), (y,), (z,), (w,), (x, y), (z, w), (x, y, z, w))


@dataclass(frozen=True)
class Summary:
    """Record logical work, source multiplicity and the digests of paths and values."""

    control: Control
    means: int
    dots: int
    bindings: int
    uses: int
    occurrences: int
    path_digest: str
    output_digest: str


def audit(
    src: Source,
    graph: Graph,
    records: tuple[Record, ...],
    events: list[Event] | None = None,
) -> Summary:
    """Walk every edge and enforce a bijection of scoped operations and reachable nodes."""
    control = graph.control
    if (
        control not in COUNTS
        or graph.bindings != src.entries
        or len(graph.roots) != 13846
        or len(src.entries) != 1978
    ):
        raise ValueError("workload")
    if (
        (len(graph.means), len(graph.dots)) != COUNTS[control]
        or len(set(graph.means)) != len(graph.means)
        or len(set(graph.dots)) != len(graph.dots)
    ):
        raise ValueError("node counts")
    groups = {g for _, gs in src.entries for g in gs}
    patterns = {tuple(map(len, gs)) for _, gs in src.entries}
    if (
        len(groups),
        sum(len(g) == 1 for g in groups),
        sum(len(g) > 1 for g in groups),
        len(patterns),
    ) != (145, 103, 42, 57):
        raise ValueError("groups")
    used: set[int] = set()
    visited: set[int] = set()
    paths = sha256()
    outputs = sha256()
    roles: Counter[tuple[Group, int]] = Counter()
    rows = vectors(src)

    # Store exact sums and denominators separately. Scope caches to this graph.
    @cache
    def evaluate_mean(index: int) -> tuple[Vector, int]:
        group = graph.means[index][1]
        if len(group) == 1:
            return rows[group[0]], 1
        total = tuple(
            sum(column) for column in zip(*(rows[i] for i in group), strict=True)
        )
        if events is not None and control == "workload":
            events.append(Event(os.getpid(), len(events), group, "resident"))
        return total, len(group)

    @cache
    def evaluate_dot(index: int) -> Fraction:
        lft, rgt = graph.dots[index]
        a, m = evaluate_mean(lft)
        b, n = evaluate_mean(rgt)
        return Fraction(sum(x * y for x, y in zip(a, b, strict=True)), m * n << 298)

    occurrences = 0
    for n, ((key, gs), record) in enumerate(zip(src.entries, records, strict=True)):
        values: list[Fraction] = []
        for f, tree in enumerate(expected(gs)):
            root = graph.roots[7 * n + f]
            terms: list[Fraction] = []
            for j, (index, pair) in enumerate(zip(root, tree, strict=True)):
                if type(index) is not int or not 0 <= index < len(graph.dots):
                    raise ValueError("dot index")
                visited.add(index)
                dot = graph.dots[index]
                for side, (m, g) in enumerate(zip(dot, pair, strict=True)):
                    if type(m) is not int or not 0 <= m < len(graph.means):
                        raise ValueError("mean index")
                    used.add(m)
                    role = gs.index(g)
                    scope = ()
                    if control == "expanded":
                        scope = (*key, f, j, role)
                    elif control == "call":
                        scope = key
                    elif control == "pattern":
                        scope = tuple(map(len, gs))
                    if graph.means[m] != (scope, g):
                        raise ValueError(f"wrong path {key} {f} {j} {side}")
                    path: Path = (key, f, j, side, role, g)
                    paths.update((repr(path) + "\n").encode())
                    roles[g, role] += 1
                    occurrences += len(g)
                terms.append(evaluate_dot(index))
            values.append(
                terms[0]
                if f < 4
                else (terms[0] + terms[1]) / 2
                if f < 6
                else (terms[0] + terms[1] - terms[2] - terms[3]) / 2
            )
        if tuple(values) != record:
            raise ValueError(f"arithmetic {key}")
        outputs.update((repr((key, values)) + "\n").encode())
    evaluate_mean.cache_clear()
    evaluate_dot.cache_clear()
    bindings = Counter((g, i) for _, gs in graph.bindings for i, g in enumerate(gs))
    if roles != Counter({k: 6 * v for k, v in bindings.items()}) or (
        bindings.total(),
        roles.total(),
        occurrences,
    ) != (7912, 47472, 65850):
        raise ValueError("multiplicity")
    if (len(used), len(visited)) != COUNTS[control]:
        raise ValueError("unreachable nodes")
    tab = dict(graph.bindings)
    first, second = tab[13, 15, 2, 5], tab[13, 15, 5, 6]
    if (
        first[2] != second[0]
        or first[2] != (133, 146)
        or tuple(map(len, first)) == tuple(map(len, second))
    ):
        raise ValueError("cross-batch witness")
    return Summary(
        control,
        len(used),
        len(visited),
        bindings.total(),
        roles.total(),
        occurrences,
        paths.hexdigest(),
        outputs.hexdigest(),
    )


@dataclass(frozen=True)
class Event:
    """Identify the process, order and group for one physical arithmetic event."""

    process: int
    sequence: int
    group: Group
    action: Action


@dataclass(frozen=True)
class Observation:
    """Bind four control runs and their physical events to one worker invocation."""

    process: int
    trace: str
    events: tuple[Event, ...]
    controls: tuple[Summary, ...]
    speedup: float | None = None


def check_observations(
    src: Source, controls: tuple[Summary, ...], workers: tuple[Observation, ...]
) -> tuple[Counter[str], ...]:
    """Check decoded observations. Process and trace origins require independent authentication."""
    if (
        len(workers) != 2
        or len({w.process for w in workers}) != 2
        or len({w.trace for w in workers}) != 2
    ):
        raise ValueError("worker isolation")
    if (
        tuple(c.control for c in controls) != tuple(COUNTS)
        or any(
            (c.means, c.dots) != COUNTS[c.control]
            or (c.bindings, c.uses, c.occurrences) != (7912, 47472, 65850)
            for c in controls
        )
        or len({(c.path_digest, c.output_digest) for c in controls}) != 1
    ):
        raise ValueError("missing control")
    required = {g for _, gs in src.entries for g in gs if len(g) > 1}
    result: list[Counter[str]] = []
    for w in workers:
        if (
            not w.trace
            or w.process <= 0
            or w.speedup is not None
            or w.controls != controls
        ):
            raise ValueError("unsupported claim or trace")
        resident: set[Group] = set()
        spilled: set[Group] = set()
        totals: Counter[str] = Counter()
        for i, e in enumerate(w.events):
            g = e.group
            if e.process != w.process or e.sequence != i or g not in required:
                raise ValueError("origin")
            if e.action == "resident" and g not in resident | spilled:
                resident.add(g)
            elif e.action == "retry" and g in resident:
                pass
            elif e.action == "spill" and g in resident:
                resident.remove(g)
                spilled.add(g)
            elif e.action == "restore" and g in spilled:
                spilled.remove(g)
                resident.add(g)
            else:
                raise ValueError("event order")
            totals[e.action] += 1
        if resident | spilled != required or totals["resident"] != 42:
            raise ValueError("resident coverage")
        result.append(totals)
    return tuple(result)


def encode_graph(graph: Graph) -> bytes:
    """Keep array offsets, root boundaries and unmodified operand references."""
    return b"".join(
        json.dumps(value, separators=(",", ":")).encode() + b"\n"
        for value in (
            graph.control,
            graph.bindings,
            graph.means,
            graph.dots,
            graph.roots,
        )
    )


def local_worker(inputs: File, trace: str) -> None:
    """One fresh process, no inherited graph, arithmetic cache or observation."""
    from dataclasses import astuple

    src = recover_panel(inputs)
    records = oracle(src)
    events: list[Event] = []
    summaries = []
    for mode in COUNTS:
        graph = build(src, mode)
        summaries.append(astuple(audit(src, graph, records, events)))
        print(encode_graph(graph).decode(), end="")
    print(
        json.dumps(
            [
                os.getpid(),
                trace,
                src.fingerprint(),
                summaries,
                list(map(astuple, events)),
            ]
        )
    )


if __name__ == "__main__":
    import sys

    local_worker(File(sys.argv[1]), sys.argv[2])
