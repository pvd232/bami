"""Join the VIPER journal to Linux and NVIDIA samples.

Run python summarize.py /path/to/measurement after the monitored job exits.
"""

import csv
import itertools
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean

folder = Path(sys.argv[1])
meta = json.loads((folder / "meta.json").read_text())
assert meta["exit_code"] == 0


def read_csv(name):
    with (folder / name).open() as f:
        return list(csv.reader(f, skipinitialspace=True))


def ts(event):
    return datetime.fromisoformat(event["recorded_at"]).timestamp()


def summarize(start, stop):
    assert stop > start

    def delta(field):
        return sum((b[field] - a[field]) * weight for a, b, weight in segments)

    segments = []
    for a, b in itertools.pairwise(host):
        left = max(a["time"], start)
        right = min(b["time"], stop)
        if right > left:
            segments.append((a, b, (right - left) / (b["time"] - a["time"])))
    samples = [data for t, data in gpu if start <= t < stop]
    return {
        "seconds": round(stop - start, 3),
        "cpu_pct": round(delta("busy") * 100 / delta("ticks"), 2),
        "iowait_pct": round(delta("iowait") * 100 / delta("ticks"), 2),
        "ram_peak_gb": round(max(b["used_ram"] for a, b, _ in segments) / 1e9, 2),
        "gpu_pct": round(mean(s[0] for s in samples), 2) if samples else None,
        "gpu_peak_pct": max((s[0] for s in samples), default=None),
        "vram_peak_mib": max((s[2] for s in samples), default=None),
        "gpu_samples": len(samples),
        **{
            k + "_mb": round(delta(k) / 1e6, 2)
            for k in (
                "read",
                "write",
                "received",
                "sent",
                "driver",
                "worker",
                "publish",
                "aria2",
            )
        },
    }


columns, *rows = read_csv("host.csv")
host = [dict(zip(columns, map(float, r), strict=True)) for r in rows]
gpu = [
    (
        datetime.strptime(row[0], "%Y/%m/%d %H:%M:%S.%f")
        .replace(tzinfo=UTC)
        .timestamp(),
        [float(v) for v in row[1:4]],
    )
    for row in read_csv("gpu.csv")
    if len(row) == 5
]
assert host[0]["time"] <= meta["start"] < meta["end"] <= host[-1]["time"]
assert all(0 < b["time"] - a["time"] < 4 for a, b in itertools.pairwise(host))
assert gpu and abs(gpu[0][0] - meta["start"]) < 3 and abs(gpu[-1][0] - meta["end"]) < 3
assert all(0 < b[0] - a[0] < 3 for a, b in itertools.pairwise(gpu))
events = [
    json.loads(line) for line in (folder / "journal.jsonl").read_text().splitlines()
]
assert events[-1]["state"] == "terminal" and events[-1]["event"] == "attempt succeeded"
starts = [
    (entry["details"]["stage_id"], ts(entry))
    for entry in events
    if entry["state"] == "running_stage"
]
captures = {
    e["details"]["stage_id"]: ts(e) for e in events if e["state"] == "publishing_stage"
}
assert len(starts) == 10 and {name for name, _ in starts} == captures.keys()
phases = [
    ("startup", meta["start"]),
    *starts,
    ("publication_wait", ts(events[-1])),
    ("end", meta["end"]),
]
result = []
for (label, a), (_, b) in itertools.pairwise(phases):
    result.append(
        {
            "phase": label,
            **summarize(a, b),
            "after_snapshot_start_s": round(b - captures[label], 3)
            if label in captures
            else None,
        }
    )
summary = summarize(meta["start"], meta["end"])
assert abs(sum(row["seconds"] for row in result) - summary["seconds"]) < 0.01
assert abs(summary["seconds"] - (meta["end_mono"] - meta["start_mono"])) < 0.5
assert sum(row["gpu_samples"] for row in result) == summary["gpu_samples"]
for field, total in summary.items():
    if field.endswith("_mb"):
        assert abs(sum(row[field] for row in result) - total) < 0.1
result.append({"phase": "total", **summary})
with (folder / "phases.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=result[0], lineterminator="\n")
    w.writeheader()
    w.writerows(result)
print((folder / "phases.csv").read_text())
