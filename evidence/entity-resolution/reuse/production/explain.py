"""Run beside bench.py and trace_workers.py with the same environment, one JSON line."""

import contextlib
import io
import json
import platform
import sys
import time
from importlib.metadata import version
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

import bench
import numpy as np
import trace_workers
from viper import _diagnostic_session as session
from viper._verification import diagnostic as check

steps, records = [], []
draw = bench.diagnostic_svg


def clocks():
    return time.perf_counter_ns(), time.thread_time_ns(), time.process_time_ns()


def elapsed(start, count=1):
    return [(b - a) / (1e6 * count) for a, b in zip(start, clocks())]


def profile(owner, name):
    fn = getattr(owner, name)

    def measure(*args, **kwargs):
        if name == "execute_many":
            steps.append({})
        start = clocks()
        result = fn(*args, **kwargs)
        times = elapsed(start)
        if steps:
            prior = steps[-1].get(name, [0, 0, 0])
            steps[-1][name] = [a + b for a, b in zip(prior, times)]
        if name == "diagnostic_svg" and not records:
            records.append(args[0])
        return result

    setattr(owner, name, measure)


def summarize(rows):
    summary = {}
    for key in rows[0]:
        values = [row[key] for row in rows]
        wall, thread, process = map(median, zip(*values))
        summary[key] = dict(
            wall=wall,
            thread=thread,
            process=process,
            off_thread=median(w - t for w, t, p in values),
        )
    return summary


def controls(record):
    raw = bench.d.canonical_json_bytes(record)
    obj = json.loads(raw)
    x = np.arange(2000, dtype=np.float64) / 2000
    y = x[::-1].copy()
    tasks = [
        ("python_10000", lambda: sum((i * 3) % 101 for i in range(10000))),
        ("version", lambda: version("viper-provenance")),
        ("sorted_json", lambda: json.dumps(obj, sort_keys=True, separators=(",", ":"))),
        ("model_decode", lambda: type(record).model_validate_json(raw)),
        ("svg", lambda: draw(record)),
        ("dot_171", lambda: [np.dot(x, y) for _ in range(171)]),
    ]
    rows = []
    for i in range(13):
        row = {}
        j = i % len(tasks)
        for name, fn in tasks[j:] + tasks[:j]:
            start = clocks()
            for _ in range(10):
                fn()
            row[name] = elapsed(start, 10)
        rows.append(row)
    return summarize(rows[1:])


for item in ("execute_many", "reload_many", "_check_inputs", "_read_record"):
    profile(bench.d, item)
profile(check, "verify_records")
profile(bench, "diagnostic_svg")
profile(session.Workers, "run")
sys.argv[1:] = ["resident", "32"]
with (
    TemporaryDirectory() as folder,
    contextlib.redirect_stdout(io.StringIO()) as output,
):
    trace_workers.main(Path(folder))
trace = json.loads(output.getvalue())
assert len(steps) == 32 and trace["benchmark"]["words"] == 10944
for row in steps:
    row["total"] = [
        sum(col)
        for col in zip(row["execute_many"], row["reload_many"], row["diagnostic_svg"])
    ]
    row["execute_outside_run"] = [
        a - b for a, b in zip(row["execute_many"], row["run"])
    ]
print(
    json.dumps(
        dict(
            parent_ms=summarize(steps[1:]),
            controls_ms=controls(records[0]),
            worker_ms=trace["warm_ms"],
            cpus=trace["cpus"],
            words=trace["benchmark"]["words"],
            os=platform.platform(),
            python=platform.python_version(),
            numpy=np.__version__,
            pydantic=version("pydantic"),
            viper=version("viper-provenance"),
        )
    )
)
