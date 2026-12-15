"""Disjoint parent intervals in each warm portable request, including all workers."""

import contextlib
import io
import json
from statistics import median
from time import perf_counter_ns, thread_time_ns

from viper import _diagnostic_session as session
from viper._verification import diagnostic as check

import measure

rows = []
stack = []


def profile(owner, name):
    original = getattr(owner, name)

    def timed(*args, **kwargs):
        if name == "execute_many":
            rows.append({})
        counts = rows[-1].setdefault(name, [0, 0])
        stack.append(counts)
        start, cpu = perf_counter_ns(), thread_time_ns()
        value = original(*args, **kwargs)
        dt, work = perf_counter_ns() - start, thread_time_ns() - cpu
        stack.pop()
        counts[0] += dt
        counts[1] += work
        if stack:
            stack[-1][0] -= dt
            stack[-1][1] -= work
        return value

    setattr(owner, name, timed)


for name in ("execute_many", "reload_many", "_check_inputs", "_read_record"):
    profile(measure.d, name)
profile(check, "verify_records")
profile(measure, "diagnostic_svg")
profile(session.Workers, "run")
with contextlib.redirect_stdout(io.StringIO()) as result:
    measure.main("portable_cosine")
run = json.loads(result.getvalue())
assert len(rows) == 32 and run["words"] == 10944
for r in rows:
    r["total"] = [sum(c) for c in zip(*r.values())]
print(
    json.dumps(
        dict(
            host=run["host"],
            digest=run["digest"],
            ms={
                key: [median(row[key][k] for row in rows[1:]) / 1e6 for k in (0, 1)]
                for key in rows[0]
            },
        )
    )
)
