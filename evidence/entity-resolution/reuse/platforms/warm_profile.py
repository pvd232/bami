"""Measure nested warm operations on the same 32-request verified workload."""

import json
from collections import defaultdict
from statistics import median
from time import perf_counter_ns

import bench
from viper import _diagnostic as model
from viper import _diagnostic_session as session
from viper import diagnostics as d
from viper._verification import diagnostic as check

times = defaultdict(list)
step = 0


def trace(owner, key, name=None):
    fn = getattr(owner, key)

    def measure(*args, **kwargs):
        global step
        if key == "execute_many":
            step += 1
        start = perf_counter_ns()
        result = fn(*args, **kwargs)
        if step > 1:
            label = name or key
            if key == "canonical_json_bytes":
                label += "." + type(args[0]).__name__
            times[label].append((step, (perf_counter_ns() - start) / 1e6))
        return result

    setattr(owner, key, measure)


for op in [
    "version",
    "_check_inputs",
    "_read_record",
    "execute_many",
    "reload_many",
    "canonical_json_bytes",
]:
    trace(d, op)
trace(model, "canonical_json_bytes")
trace(check, "verify_records")
trace(session.Workers, "run")
trace(bench, "diagnostic_svg")
bench.main()
assert step == 32
print(
    json.dumps(
        {
            k: [
                round(median(sum(t for n, t in v if n == i) for i in range(2, 33)), 4),
                len(v) / 31,
            ]
            for k, v in times.items()
        }
    )
)
