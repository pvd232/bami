"""Run the unmodified driver with the same parent CPU and controlled worker placement."""

import json
import os
import sys
from pathlib import Path

from viper import _diagnostic_session as session

import measure as bench


def topology():
    groups = {}
    for cpu in sorted(os.sched_getaffinity(0)):
        base = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
        siblings = (base / "thread_siblings_list").read_text().strip()
        groups.setdefault(siblings, []).append(cpu)
    return list(groups.values())


cores = topology()
assert len(cores) >= 3 and all(len(c) == 2 for c in cores), cores
mode = sys.argv[1]
a, b, p = cores[:3]
# Use a fixed third core for the parent in the isolated comparisons.
turn = int(sys.argv[2]) % 2
a, b = (b, a) if turn else (a, b)
mapping = {
    "shared": (p[0], a[0], a[1]),
    "separate": (p[0], a[0], b[0]),
    "compact": (a[0], a[0], a[1]),
    "free": (None, None, None),
}
parent, left, right = mapping[mode]
if parent is not None:
    os.sched_setaffinity(0, {parent})
original = bench.d.execute_many
pids = []


def execute(*args, **kwargs):
    result = original(*args, **kwargs)
    actual = [child.pid for child in session.current.get().workers._children]
    if not pids:
        pids.extend(actual)
        for pid, cpu in zip(pids, (left, right), strict=True):
            if cpu is not None:
                os.sched_setaffinity(pid, {cpu})
        placements = [sorted(os.sched_getaffinity(pid)) for pid in [0, *pids]]
        if parent is not None:
            assert placements == [[parent], [left], [right]]
        print(
            json.dumps({"mode": mode, "cores": cores, "placement": placements}),
            file=sys.stderr,
        )
    assert actual == pids
    return result


bench.d.execute_many = execute
sys.argv[1:] = ["resident", "32"]
bench.main("portable_cosine")
