"""Run from an isolated BAMI environment with both candidate checkouts."""

import json
import os
import resource
import struct
from itertools import combinations
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np
from bami.diagnostics.saved_fit import ROOT, diagnostic_plan

from viper import diagnostics as d
from viper.references import FileIdentity
from viper.visualization import diagnostic_svg


def cpu_seconds() -> float:
    """Include the parent and both reaped children, user and system time."""
    total = 0.0
    for who in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN):
        times = resource.getrusage(who)
        total += times.ru_utime + times.ru_stime
    return total


def main() -> None:
    """Compare the same frozen plan, owner count and verification policy."""
    exe = Path(os.environ["VIPER_CHECKER"])
    pin = FileIdentity(
        sha256=os.environ["APPROVED_CHECKER_SHA256"], bytes=exe.stat().st_size
    )
    plan, path = diagnostic_plan(
        Path(os.environ["BAMI_SAVED_RUN"]), pin, "bitwise", all_pairs=True
    )
    paths = {
        "root": ROOT,
        "binary": exe,
        "artifact": path,
        "store": Path(os.environ["OUT"]),
    }
    with np.load(path) as data:
        weights = data["programs"]
        identifiers = data["retained_cluster_ids"].tolist()
    positions = list(combinations(range(len(weights)), 2))
    expected = []
    for i, j in positions:
        x = weights[i].astype(np.float64)
        y = weights[j].astype(np.float64)
        score = np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y))
        expected.append(struct.pack("<d", score))
    assert len(plan.calls) == len(expected) == 171
    print(
        json.dumps(
            dict(
                runtime=plan.runtime.model_dump(),
                checker=pin.sha256,
                pairs=len(expected),
            )
        ),
        flush=True,
    )
    tokens = set()
    counts = (1, 2, 4, 8, 16, 32)
    for n in counts:
        for trial in range(4):
            for mode in ("fresh", "group") if trial % 2 else ("group", "fresh"):
                owners = tuple(
                    d.new_origin("inspect_control_programs") for _ in range(n)
                )
                with d.session():
                    cpu_start = cpu_seconds()
                    start = perf_counter()
                    if mode == "fresh":
                        refs = tuple(
                            d.execute(plan, origin=origin, **paths) for origin in owners
                        )
                    else:
                        refs = d.execute_many(plan, origins=owners, **paths)
                    mid = perf_counter()
                    if mode == "fresh":
                        records = tuple(d.reload(plan, ref, **paths) for ref in refs)
                    else:
                        records = d.reload_many(plan, refs, **paths)
                    end = perf_counter()
                plots = [diagnostic_svg(record) for record in records]
                drawn = perf_counter()
                cpu_ms = (cpu_seconds() - cpu_start) * 1000 / n
                assert len(records) == n
                for origin, record, plot in zip(owners, records, plots, strict=True):
                    address = record.select("cosine_13_15").address
                    assert address == (
                        origin.run,
                        origin.attempt,
                        origin.stage,
                        origin.file,
                        105,
                    )
                    assert plot.count("data-ordinal=") == len(expected)
                    for side in (record.measurement, record.verification):
                        assert side.origin == origin and side.execution not in tokens
                        tokens.add(side.execution)
                        for k, row in enumerate(side.observations):
                            i, j = positions[k]
                            assert row.ordinal == k
                            assert row.binding == (
                                ("left", identifiers[i], i),
                                ("right", identifiers[j], j),
                            )
                            assert struct.pack("<d", row.outcome.value) == expected[k]
                        assert len(side.observations) == len(expected)
                times = [1000 * t / n for t in (mid - start, end - mid, drawn - end)]
                sizes = [(paths["store"] / o.file).stat().st_size for o in owners]
                print(
                    json.dumps(
                        dict(
                            owners=n,
                            trial=trial,
                            mode=mode,
                            execute_ms=times[0],
                            reload_ms=times[1],
                            draw_ms=times[2],
                            bytes=median(sizes),
                            total_ms=sum(times),
                            cpu_ms=cpu_ms,
                        )
                    ),
                    flush=True,
                )
    assert len(tokens) == 16 * sum(counts)


if __name__ == "__main__":
    main()
