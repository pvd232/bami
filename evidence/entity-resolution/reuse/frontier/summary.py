"""Check per-session results and report cold and warm wall times separately."""

import json
from math import ceil
from pathlib import Path
from statistics import median

PORTABLE = "ba6912ba1fcf1a490d6119cfe4101552271a99cd477b4a4a3853115f0c26b42e"


def get(name):
    path = Path(name + ".jsonl")
    if not path.exists():
        path = Path("linux") / path
    entries = [json.loads(line) for line in path.read_text().splitlines()]
    for row in entries:
        if "steps" in row:
            assert len(row["steps"]) * row["group"] * 342 == row["words"]
            if row["policy"] == "portable_cosine":
                assert row["digest"] == PORTABLE
    return entries


def report(group):
    assert len(group) == 4
    assert len({r["group"] for r in group}) == 1
    for r in group:
        width = r["group"]
        assert len(r["steps"]) == (32 if width == 1 else 1 + 32 // width)
        assert all(abs(sum(step[:3]) - step[3]) < 1e-6 for step in r["steps"])
    warm = [median(s[-1] for s in r["steps"][1:]) for r in group]
    cold = median(r["steps"][0][-1] for r in group)
    p = sorted(s[-1] for r in group for s in r["steps"][1:])
    return [
        round(x, 3)
        for x in (
            cold,
            median(warm),
            median(warm) / group[0]["group"],
            p[ceil(0.95 * len(p)) - 1],
        )
    ]


for host in ("mac", "linux"):
    print(host, "first ms, warm ms, warm ms/owner, pooled warm p95 ms")
    for policy in ("portable_cosine", "bitwise"):
        digests = set()
        for variant in ("installed", "final"):
            group = get(f"{host}-pair-{variant}-{policy}")
            assert all(r["group"] == 1 and r["policy"] == policy for r in group)
            if policy == "portable_cosine":
                stages = [
                    median(median(s[k] for s in r["steps"][1:]) for r in group)
                    for k in range(3)
                ]
                under = sum(s[-1] < 13.5 for r in group for s in r["steps"][1:])
                print(
                    "execute, reload, SVG",
                    [round(v, 3) for v in stages],
                    "under 13.5 ms",
                    under,
                )
            digests.update(r["digest"] for r in group)
            print(variant, policy, report(group))
        assert len(digests) == 1
    if not (
        Path(host + "-curve.jsonl").is_file()
        or Path("linux", host + "-curve.jsonl").is_file()
    ):
        continue
    sizes = get(host + "-retention")
    assert [r["width"] for r in sizes] == [1, 2, 4, 8, 16, 32, 1]
    assert all(r["encoded"] == sizes[0]["encoded"] * r["width"] for r in sizes)
    data = get(host + "-curve")
    assert len(data) == 24 and all(r["policy"] == "portable_cosine" for r in data)
    for width in (1, 2, 4, 8, 16, 32):
        stats = report([r for r in data if r["group"] == width])
        print(width, stats, next(r["encoded"] for r in sizes if r["width"] == width))
    profile = get(host + "-final-profile")
    assert len(profile) == 4 and all(r["digest"] == PORTABLE for r in profile)
    for k, label in enumerate(("wall", "parent CPU")):
        print(
            label,
            {
                key: round(median(r["ms"][key][k] for r in profile), 3)
                for key in profile[0]["ms"]
            },
        )

for host in ("mac", "linux"):
    first = get(f"{host}-first")
    assert len(first) == 6 and all(r["digest"] == PORTABLE for r in first)
    print(host, "first request", round(median(r["total"] for r in first), 3))
    for k in first[0]["ms"]:
        print(k, round(median(r["ms"][k] for r in first), 3))
    for role in ("measurement", "verification"):
        print(
            role,
            {
                k: round(median(r["workers"][role][k] for r in first), 3)
                for k in first[0]["workers"][role]
            },
        )
    trials = get(f"{host}-compare")
    probes = get(f"{host}-score")
    assert len(trials) == len(probes) == 8
    assert all(r["policy"] == "portable_cosine" and r["group"] == 1 for r in trials)
    assert all(r["scores"] == PORTABLE and len(r["ms"]) == 4 for r in probes)
    assert [r["checker"] for r in trials] == [r["sha"] for r in probes]
    pins = {r["sha"] for r in probes}
    assert len(pins) == 2
    for label in ("original", "candidate"):
        runs = [r for r in probes if r["build"] == label]
        assert len(runs) == 4 and len({r["sha"] for r in runs}) == 1
        measured = [r for r in trials if r["checker"] == runs[0]["sha"]]
        print(
            host,
            label,
            "checker",
            round(median(ms for r in runs for ms in r["ms"]), 3),
            "session",
            report(measured),
        )
    costs = get(f"{host}-utilization")
    assert len(costs) == 16 and all(r["digest"] == PORTABLE for r in costs)
    for n in (0, 1, 2, 4):
        runs = [r for r in costs if r["threads"] == n]
        assert len(runs) == 4
        print(
            host,
            n,
            "elapsed and CPU",
            [round(median(r[k] for r in runs), 2) for k in ("wall", "cpu")],
        )
    assert Path(host + "-attack.txt").read_text().strip() == (
        "checked 4032 zero norm 250 rejected 16 "
        "5f95f72d676badd836ba79f26ed3dcb46485119303c993898b28dc4a4a6e4673"
    )
