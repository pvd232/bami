"""Instrument one resident 32-request run. Use bench.py for actual timing.

Run python trace_workers.py resident 32 with the same environment as bench.py.
Linux VIPER_CPUS=i,j binds the measurement and verification workers at startup.
The caller independently chooses the parent's affinity. Output is one JSON line.
"""

import contextlib
import io
import json
import os
import sys
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from threading import local
from time import perf_counter_ns as clock
from time import thread_time_ns as cpu
from types import SimpleNamespace


def affinity():
    return sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None


def worker(index, dest):
    pins = os.environ.get("VIPER_CPUS")
    if pins:
        pin = int(pins.split(",")[index])
        os.sched_setaffinity(0, {pin})
        assert affinity() == [pin]
    # Load VIPER and its numeric libraries only after setting CPU affinity.
    from viper._workers import diagnostic as w

    rows = []
    check, score, invoke = w.Job.check, w._score, w._Call.invoke
    dump = w.executions_json.dump_json

    def job_check(job):
        row = {"role": job.purpose, "check_start": clock(), "cpu_start": cpu()}
        rows.append(row)
        t = clock()
        answer = check(job)
        row["check"] = (clock() - t) / 1e6
        return answer

    def metric(call):
        t = clock()
        value = invoke(call)
        spent = clock() - t
        rows[-1]["metric_ns"] += spent
        rows[-1]["calls"] += 1
        return value

    def scoring(job, ready):
        row = rows[-1]
        row.update(metric_ns=0, calls=0)
        t = clock()
        reports = score(job, ready)
        row["score"] = (clock() - t) / 1e6
        row["invoke"] = row.pop("metric_ns") / 1e6
        return reports

    def encoding(reports):
        t = clock()
        data = dump(reports)
        end = clock()
        row = rows[-1]
        row["encode"] = (end - t) / 1e6
        row["worker_wall"] = (end - row.pop("check_start")) / 1e6
        row["worker_cpu"] = (cpu() - row.pop("cpu_start")) / 1e6
        return data

    w.Job.check, w._Call.invoke, w._score = job_check, metric, scoring
    w.executions_json = SimpleNamespace(dump_json=encoding)
    w._serve()
    # Leave IPC and hot request handling unchanged. Write once after EOF.
    dest.write_text(json.dumps({"affinity": affinity(), "rows": rows}))


def main(folder):
    import bench
    from viper import _diagnostic_session as s

    target = ("-m", "viper._workers.diagnostic", "--serve")
    launch, delegate, parse = (
        s.subprocess.Popen,
        s._request,
        s.executions_json.validate_json,
    )
    local_request = local()
    paths, by_pid, group_ms = [], {}, []
    run = s.Workers.run

    def spawn(command, **kwargs):
        if tuple(command[1:]) != target:
            return launch(command, **kwargs)
        index = len(paths)
        dest = folder / f"worker{index}.json"
        paths.append(dest)
        kwargs["stderr"] = None
        child = launch(
            [
                command[0],
                str(Path(__file__).resolve()),
                "--trace-worker",
                str(index),
                str(dest),
            ],
            **kwargs,
        )
        by_pid[child.pid] = []
        return child

    def decode(reply):
        t = clock()
        parsed = parse(reply)
        end = clock()
        row = local_request.row
        row["roundtrip"] = (t - row.pop("start")) / 1e6
        row["decode"] = (end - t) / 1e6
        row["reply_bytes"] = len(reply)
        return parsed

    def request(child, message):
        row = {}
        local_request.row = row
        row["start"] = t = clock()
        result = delegate(child, message)
        row["request"] = (clock() - t) / 1e6
        row["role"] = result[0].purpose
        by_pid[child.pid].append(row)
        return result

    def pair(self, job):
        t = clock()
        result = run(self, job)
        group_ms.append((clock() - t) / 1e6)
        return result

    s.subprocess = SimpleNamespace(
        Popen=spawn, PIPE=s.subprocess.PIPE, DEVNULL=s.subprocess.DEVNULL
    )
    s._request = request
    s.executions_json = SimpleNamespace(validate_json=decode)
    s.Workers.run = pair
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        bench.main()
    original = json.loads(output.getvalue())
    assert len(paths) == 2 and len(group_ms) == 32 and original["words"] == 10944
    traces, cpus = {}, {}
    for path, records in zip(paths, by_pid.values(), strict=True):
        child = json.loads(path.read_text())
        role = child["rows"][0]["role"]
        assert len(records) == len(child["rows"]) == 32
        cpus[role] = child["affinity"]
        for record, row in zip(records, child["rows"], strict=True):
            assert row.pop("role") == record.pop("role") == role
            assert row.pop("calls") == 171
            record.update(row)
        traces[role] = records
    assert set(traces) == {"measurement", "verification"}
    warm = {
        role: {
            k: median(row[k] for row in rows[1:]) for k in rows[0] if k != "reply_bytes"
        }
        for role, rows in traces.items()
    }
    print(
        json.dumps(
            {
                "benchmark": original,
                "cpus": {"parent": affinity(), **cpus},
                "warm_ms": {**warm, "workers_run": median(group_ms[1:])},
                "workers_run_ms": group_ms,
                "traces": traces,
            }
        )
    )


if __name__ == "__main__":
    if sys.argv[1:2] == ["--trace-worker"]:
        worker(int(sys.argv[2]), Path(sys.argv[3]))
    else:
        if not sys.argv[1:]:
            sys.argv.extend(["resident", "32"])
        if sys.argv[1:] != ["resident", "32"] or not __debug__:
            raise SystemExit(
                "Run with assertions enabled: python trace_workers.py resident 32"
            )
        if os.environ.get("VIPER_CPUS"):
            pins = os.environ["VIPER_CPUS"].split(",")
            if (
                len(pins) != 2
                or not all(p.isdigit() for p in pins)
                or not hasattr(os, "sched_setaffinity")
            ):
                raise SystemExit(
                    "VIPER_CPUS requires two Linux CPU numbers, e.g. VIPER_CPUS=0,1"
                )
        with TemporaryDirectory() as tmp:
            main(Path(tmp))
