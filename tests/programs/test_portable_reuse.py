"""Local saved-fit controls and live Lean replay. No external receipt credit."""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import pytest

from bami.diagnostics import portable_reuse as reuse
from bami.diagnostics.portable_selection import recover_panel

ROOT = Path(os.environ["BAMI_PORTABLE_INPUTS"])
LEAN = Path(__file__).resolve().parents[2] / "lean"


def worker(src: reuse.Source) -> tuple[reuse.Observation, bytes]:
    """Start a fresh interpreter and bind its private graph to its identity."""
    token = uuid4().hex
    with subprocess.Popen(
        [sys.executable, "-m", reuse.__name__, str(ROOT), token], stdout=subprocess.PIPE
    ) as proc:
        try:
            data, _ = proc.communicate(timeout=300)
        except subprocess.TimeoutExpired:
            proc.kill()
            raise
        assert proc.returncode == 0
        paths, footer = data.rstrip(b"\n").rsplit(b"\n", 1)
        pid, trace, identity, controls, events = json.loads(footer)
        assert (pid, trace, identity) == (proc.pid, token, src.fingerprint())
        assert paths.count(b"\n") == 5 * len(reuse.COUNTS) - 1
        obs = reuse.Observation(
            pid,
            trace,
            tuple(reuse.Event(p, i, tuple(g), a) for p, i, g, a in events),
            tuple(reuse.Summary(*c) for c in controls),
        )
        print("local", pid, trace, identity, controls, events)
        return obs, paths + b"\n"


def line(value: object) -> bytes:
    """Serialize one compact JSON value with its line delimiter."""
    return json.dumps(value, separators=(",", ":")).encode() + b"\n"


def wire(w: reuse.Observation, paths: bytes) -> bytes:
    """Combine worker identities, counts, arithmetic events and full graph data."""
    return (
        line([w.process, [w.trace, w.speedup is not None]])
        + line([[c.control, [c.means, c.dots]] for c in w.controls])
        + line([[c.bindings, [c.uses, c.occurrences]] for c in w.controls])
        + line([[e.process, [e.sequence, [e.group, e.action]]] for e in w.events])
        + paths
    )


def replay(data: bytes, accepted: bool) -> None:
    """Compare the compiled Lean decision with the expected verdict."""
    result = subprocess.run(
        [LEAN / ".lake/build/bin/replayCounts"],
        check=False,
        input=data,
        capture_output=True,
        cwd=LEAN,
        timeout=300,
    )
    assert result.stderr == b""
    assert (result.returncode, result.stdout) == (
        (0, b"true\n") if accepted else (1, b"false\n")
    )


type Live = tuple[reuse.Source, reuse.Observation, reuse.Observation, bytes, bytes]


@pytest.fixture(scope="module")
def live() -> Live:
    """Build the Lean executable and collect two independent worker accounts."""
    src = recover_panel(ROOT)
    # Compile the checked interpreter once, then use a fresh process per replay.
    subprocess.run(["lake", "build", "replayCounts"], cwd=LEAN, check=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        left, right = pool.submit(worker, src), pool.submit(worker, src)
        a, x = left.result()
        b, y = right.result()
    assert x == y
    return src, a, b, x, y


def test_live_rejections(live: Live):
    """Reject copied identities, incorrect counts and damaged graphs in Lean."""
    src, a, b, x, y = live
    start = line(src.labels) + line(src.pairs) + wire(a, x)
    for bad in (
        replace(b, trace=a.trace),
        replace(b, events=a.events),
        replace(b, speedup=2.0),
        replace(b, controls=tuple(replace(c, uses=c.bindings) for c in b.controls)),
    ):
        replay(start + wire(bad, y), False)
    fields = y.splitlines(keepends=True)
    roots = json.loads(fields[4])
    roots[6].pop()
    fields[4] = line(roots)
    replay(start + wire(b, b"".join(fields)), False)
    fields = y.splitlines(keepends=True)
    dots = json.loads(fields[3])
    dots[0].reverse()
    fields[3] = line(dots)
    replay(start + wire(b, b"".join(fields)), False)


type Saved = tuple[
    reuse.Source,
    tuple[reuse.Record, ...],
    tuple[reuse.Graph, ...],
    tuple[reuse.Summary, ...],
]


@pytest.fixture(scope="module")
def saved(live: Live) -> Saved:
    """Build the independent source expansion and reference values once."""
    src, a, b, _, _ = live
    assert reuse.check_observations(src, a.controls, (a, b)) == (
        {"resident": 42},
        {"resident": 42},
    )
    graphs = tuple(reuse.build(src, c) for c in reuse.COUNTS)
    return src, reuse.oracle(src), graphs, a.controls


def test_match_graph_and_uses(saved: Saved, live: Live):
    """Check all four controls and the group shared across two call patterns."""
    panel, a, b, x, y = live
    replay(line(panel.labels) + line(panel.pairs) + wire(a, x) + wire(b, y), True)
    src, _, graphs, controls = saved
    assert [(s.means, s.dots) for s in controls] == [
        (47472, 23736),
        (7912, 7912),
        (1781, 6456),
        (145, 4639),
    ]
    assert {(s.bindings, s.uses, s.occurrences) for s in controls} == {
        (7912, 47472, 65850)
    }
    assert len({(s.path_digest, s.output_digest) for s in controls}) == 1
    graph = graphs[-1]
    keys = list(dict(src.entries))
    left, right = [
        graph.dots[graph.roots[7 * keys.index(k)][0]][side]
        for k, side in [((13, 15, 2, 5), 1), ((13, 15, 5, 6), 0)]
    ]
    assert left == right and graph.means[left] == ((), (133, 146))


def test_dropped_consumer(saved: Saved):
    """Reject a lost use even when the same value is available elsewhere."""
    src, rows, graphs, _ = saved
    g = graphs[-1]
    with pytest.raises(ValueError):
        reuse.audit(
            src, replace(g, roots=(*g.roots[:6], g.roots[6][:-1], *g.roots[7:])), rows
        )


def test_reused_worker(saved: Saved, live: Live):
    """Require distinct invocations for measurement and verification."""
    src, _, _, controls = saved
    _, a, b, _, _ = live
    for bad in (a, replace(b, trace=a.trace), replace(b, events=a.events)):
        with pytest.raises(ValueError):
            reuse.check_observations(src, controls, (a, bad))


def test_cross_role_substitution(saved: Saved):
    """Detect a source edge bound to the wrong operand role."""
    src, rows, graphs, _ = saved
    g = graphs[-1]
    with pytest.raises(ValueError):
        reuse.audit(src, replace(g, dots=(g.dots[0][::-1], *g.dots[1:])), rows)


def test_false_savings(saved: Saved, live: Live):
    """Reject performance claims inferred solely from logical counts."""
    src, _, _, controls = saved
    _, a, b, _, _ = live
    for bad in (
        replace(b, speedup=1.5),
        replace(b, events=()),
        replace(b, events=b.events[:-1]),
    ):
        with pytest.raises(ValueError):
            reuse.check_observations(src, controls, (a, bad))


def test_bindings_as_expanded_uses(saved: Saved, live: Live):
    """Distinguish original uses from the four bindings in each comparison."""
    src, _, _, controls = saved
    _, a, b, _, _ = live
    with pytest.raises(ValueError):
        reuse.check_observations(
            src,
            controls,
            (
                a,
                replace(
                    b, controls=tuple(replace(c, uses=c.bindings) for c in controls)
                ),
            ),
        )


def test_event_fixture(saved: Saved, live: Live):
    """Distinguish legitimate retries and spills from invented work."""
    src, _, _, controls = saved
    _, a, b, _, _ = live

    def extra(actions: list[reuse.Action]):
        return replace(
            b,
            events=b.events
            + tuple(
                reuse.Event(b.process, i + 42, b.events[0].group, x)
                for i, x in enumerate(actions)
            ),
        )

    assert reuse.check_observations(
        src, controls, (a, extra(["spill", "restore", "retry"]))
    )[1] == {"resident": 42, "spill": 1, "restore": 1, "retry": 1}
    invalid: tuple[list[reuse.Action], ...] = (
        ["restore"],
        ["resident"],
        ["spill", "retry"],
    )
    for actions in invalid:
        with pytest.raises(ValueError):
            reuse.check_observations(src, controls, (a, extra(actions)))


def test_wrong_exact_output(saved: Saved):
    """Catch an exact result that disagrees with its original expression."""
    src, rows, graphs, _ = saved
    changed = ((*rows[0][:-1], rows[0][-1] + 1), *rows[1:])
    with pytest.raises(ValueError, match="arithmetic"):
        reuse.audit(src, graphs[-1], changed)


def test_split_dot(saved: Saved, live: Live):
    """Reject a duplicated product with a redirected consumer."""
    src, rows, graphs, _ = saved
    _, a, b, x, y = live
    g = graphs[-1]
    assert len(g.dots) == 4639 and g.roots[0] == (0,) and g.roots[4][0] == 0
    split = replace(g, dots=(*g.dots, g.dots[0]), roots=((4639,), *g.roots[1:]))
    with pytest.raises(ValueError, match="node counts"):
        reuse.audit(src, split, rows)
    original = reuse.encode_graph(g)
    assert y.endswith(original)
    changed = y.removesuffix(original) + reuse.encode_graph(split)
    assert changed != y
    start = line(src.labels) + line(src.pairs) + wire(a, x)
    replay(start + wire(b, changed), False)
    # Even a report matching the inflated table must fail.
    inflated = replace(
        b, controls=(*b.controls[:-1], replace(b.controls[-1], dots=4640))
    )
    replay(start + wire(inflated, changed), False)


def test_reported_counts(live: Live):
    """Require reported table sizes to agree with the actual graph."""
    src, a, b, x, y = live
    header = line(src.labels) + line(src.pairs)
    for bad in (replace(a.controls[-1], means=146), replace(a.controls[-1], dots=4640)):
        changed = replace(a, controls=(*a.controls[:-1], bad))
        with pytest.raises(ValueError):
            reuse.check_observations(src, b.controls, (changed, b))
        replay(header + wire(changed, x) + wire(b, y), False)


def test_indexed_links(saved: Saved, live: Live):
    """Allow consistent relabeling and reject broken links at both boundaries."""
    src, rows, graphs, controls = saved
    _, a, b, x, y = live
    g = graphs[-1]
    start = line(src.labels) + line(src.pairs) + wire(a, x)
    prefix = y.removesuffix(reuse.encode_graph(g))
    assert len(prefix) < len(y)

    # A permutation preserves sharing when all references move with the table.
    permuted = replace(
        g,
        dots=g.dots[::-1],
        roots=tuple(tuple(len(g.dots) - 1 - i for i in root) for root in g.roots),
    )
    assert reuse.audit(src, permuted, rows) == controls[-1]
    replay(start + wire(b, prefix + reuse.encode_graph(permuted)), True)
    for bad in (
        replace(g, roots=((len(g.dots),), *g.roots[1:])),
        replace(g, dots=((len(g.means), g.dots[0][1]), *g.dots[1:])),
        replace(g, dots=(g.dots[1], *g.dots[1:])),
        replace(g, roots=((), (*g.roots[0], *g.roots[1]), *g.roots[2:])),
    ):
        with pytest.raises(ValueError):
            reuse.audit(src, bad, rows)
        replay(start + wire(b, prefix + reuse.encode_graph(bad)), False)
