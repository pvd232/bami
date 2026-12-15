"""Compare saved-fit diagnostic latency with a fixed checker on one CPU VM."""

import json
import os
import struct
import sys
from itertools import combinations
from pathlib import Path
from time import perf_counter as now

import numpy as np
from bami.diagnostics.saved_fit import ROOT, diagnostic_plan
from viper import diagnostics as d
from viper.references import FileIdentity
from viper.visualization import diagnostic_svg


def main():
    mode, count = sys.argv[1], int(sys.argv[2])
    binary = Path(os.environ["VIPER_CHECKER"])
    checker = FileIdentity(
        sha256=os.environ["APPROVED_CHECKER_SHA256"], bytes=binary.stat().st_size
    )
    plan, path = diagnostic_plan(
        Path(os.environ["BAMI_SAVED_RUN"]), checker, "bitwise", all_pairs=True
    )
    paths = {
        "root": ROOT,
        "binary": binary,
        "artifact": path,
        "store": Path(os.environ["OUT"]),
    }
    with np.load(path) as fit:
        keys = fit["retained_cluster_ids"].tolist()
        rows = fit["programs"]
    expected = []
    for i, j in combinations(range(len(keys)), 2):
        x, y = rows[i].astype(np.float64), rows[j].astype(np.float64)
        expected.append(
            (
                (("left", keys[i], i), ("right", keys[j], j)),
                struct.pack(
                    "<d", np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y))
                ),
            )
        )
    assert len(expected) == 171
    owners = tuple(d.new_origin("inspect_control_programs") for _ in range(count))
    groups = [owners] if mode == "batch" else [(o,) for o in owners]
    samples, history = [], []
    session = d.session(reuse_workers=True) if mode == "resident" else d.session()
    start = now()
    with session:
        for group in groups:
            t = now()
            refs = d.execute_many(plan, origins=group, **paths)
            mid = now()
            records = d.reload_many(plan, refs, **paths)
            read = now()
            plots = tuple(diagnostic_svg(record) for record in records)
            end = now()
            history.extend(zip(group, refs, records, plots, strict=True))
            samples.append(
                [
                    1000 * (mid - t),
                    1000 * (read - mid),
                    1000 * (end - read),
                    1000 * (end - t),
                ]
            )
    elapsed = 1000 * (now() - start)
    ids = set()
    for origin, ref, record, plot in history:
        assert ref.identity.bytes == (paths["store"] / origin.file).stat().st_size
        assert plot.count("data-ordinal=") == 171
        assert record.select("cosine_13_15").address == (
            origin.run,
            origin.attempt,
            origin.stage,
            origin.file,
            105,
        )
        for worker in (record.measurement, record.verification):
            assert worker.origin == origin and worker.execution not in ids
            ids.add(worker.execution)
            for k, (row, (binding, value)) in enumerate(
                zip(worker.observations, expected, strict=True)
            ):
                assert (
                    row.ordinal == k
                    and row.binding == binding
                    and row.field == plan.calls[k].field
                )
                assert struct.pack("<d", row.outcome.value) == value
    assert len(ids) == 2 * count
    print(
        json.dumps(
            {
                "variant": Path(d.__file__).parents[2].name,
                "mode": mode,
                "n": count,
                "ms": elapsed,
                "per": elapsed / count,
                "close_ms": elapsed - sum(s[-1] for s in samples),
                "steps": samples,
                "words": len(ids) * len(expected),
                "checker": checker.sha256,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
