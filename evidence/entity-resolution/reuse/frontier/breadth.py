"""Run a matched warm diagnostic including publication, reload and SVG rendering."""

import json
import os
import platform
import struct
import sys
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from time import perf_counter_ns

import numpy as np
from bami.diagnostics.checker import BINARY, checker_pin
from bami.diagnostics.saved_fit import ROOT, diagnostic_plan
from viper import diagnostics as d
from viper.visualization import diagnostic_svg


def main(policy):
    """Check all evidence outside the timed intervals."""
    plan, path = diagnostic_plan(
        Path(os.environ["BAMI_SAVED_RUN"]), checker_pin(), policy, all_pairs=True
    )
    store = Path(os.environ["OUT"])
    paths = dict(root=ROOT, binary=BINARY, artifact=path, store=store)
    with np.load(path) as fit:
        keys = fit["retained_cluster_ids"].tolist()
        rows = fit["programs"].astype(np.float64)
    pairs = list(combinations(range(len(keys)), 2))
    assert len(pairs) == len(plan.calls) == 171
    expected = "ba6912ba1fcf1a490d6119cfe4101552271a99cd477b4a4a3853115f0c26b42e"
    if policy == "bitwise":
        expected = sha256(
            b"".join(
                struct.pack(
                    ">d", np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y))
                )
                for x, y in combinations(rows, 2)
            )
        ).hexdigest()
    width = int(os.environ.get("GROUP_SIZE", "1"))
    assert width in (1, 2, 4, 8, 16, 32)
    owners = [
        d.new_origin("inspect_control_programs")
        for _ in range(32 + (width if width > 1 else 0))
    ]
    history, steps = [], []
    with d.session(reuse_workers=True):
        for offset in range(0, len(owners), width):
            group = tuple(owners[offset : offset + width])
            start = perf_counter_ns()
            refs = d.execute_many(plan, origins=group, **paths)
            mid = perf_counter_ns()
            records = d.reload_many(plan, refs, **paths)
            read = perf_counter_ns()
            plots = tuple(diagnostic_svg(record) for record in records)
            end = perf_counter_ns()
            steps.append(
                [
                    (mid - start) / 1e6,
                    (read - mid) / 1e6,
                    (end - read) / 1e6,
                    (end - start) / 1e6,
                ]
            )
            history.extend(zip(group, refs, records, plots, strict=True))
    ids = set()
    for owner, ref, record, plot in history:
        assert ref.identity.bytes == (store / owner.file).stat().st_size
        assert plot.count("data-ordinal=") == 171
        for worker in (record.measurement, record.verification):
            assert worker.origin == owner and worker.execution not in ids
            ids.add(worker.execution)
            words = sha256()
            for ordinal, ((i, j), row) in enumerate(
                zip(pairs, worker.observations, strict=True)
            ):
                assert row.binding == (("left", keys[i], i), ("right", keys[j], j))
                assert row.field == plan.calls[ordinal].field and row.ordinal == ordinal
                words.update(struct.pack(">d", row.outcome.value))
            assert words.hexdigest() == expected
    assert len(ids) == 2 * len(owners)
    print(
        json.dumps(
            dict(
                policy=policy,
                group=width,
                steps=steps,
                digest=expected,
                words=len(ids) * 171,
                host=platform.system(),
                machine=platform.machine(),
                runtime=plan.runtime.viper,
                python=platform.python_version(),
                numpy=np.__version__,
                checker=plan.checker.sha256,
            )
        ),
        flush=True,
    )


if __name__ == "__main__":
    main(sys.argv[1])
