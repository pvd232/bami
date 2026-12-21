"""Measure one run on a dedicated Linux GPU worker.

From a clean checkout run .venv/bin/python /path/to/observe.py /tmp/measurement.
Use a fresh output directory outside the repository on each invocation.
"""

import csv
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

root = Path.cwd()
out = Path(sys.argv[1]).resolve()
out.mkdir(mode=0o700, parents=True, exist_ok=False)
proc = Path("/proc")
devices = [
    p for p in Path("/sys/block").iterdir() if p.name.startswith(("sd", "vd", "nvme"))
]
assert devices
last_io = {}
groups = ("driver", "publish", "worker", "aria2")
io = [0] * len(groups)


def logical_reads():
    """Sample read() bytes including page cache. Short-lived processes can be missed."""
    for p in proc.glob("[0-9]*"):
        try:
            if p.stat().st_uid != os.getuid() or p.name == str(os.getpid()):
                continue
            if not p.joinpath("comm").read_text().startswith(("python", "aria2c")):
                continue
            cmd = p.joinpath("cmdline").read_bytes()
            if b"run_pipeline.py" in cmd:
                role = 0
            elif b"_offload_worker" in cmd:
                role = 1
            elif b"viper._workers" in cmd:
                role = 2
            elif b"aria2c" in cmd:
                role = 3
            else:
                continue
            read = int(p.joinpath("io").read_text().splitlines()[0].split()[1])
            io[role] += max(0, read - last_io.get(p.name, 0))
            last_io[p.name] = read
        except OSError, IndexError, ValueError:
            continue
    return io


def counters():
    cpu = list(map(int, (proc / "stat").read_text().splitlines()[0].split()[1:9]))
    mem = {
        s.split()[0]: int(s.split()[1]) * 1024
        for s in (proc / "meminfo").read_text().splitlines()
        if s.startswith(("MemTotal:", "MemAvailable:"))
    }
    disk = [(d / "stat").read_text().split() for d in devices]
    net = [
        s.split(":")[1].split()
        for s in (proc / "net/dev").read_text().splitlines()[2:]
        if s.split(":")[0].strip() != "lo"
    ]
    return (
        time.time(),
        time.monotonic(),
        sum(cpu),
        sum(cpu) - cpu[3] - cpu[4],
        cpu[4],
        mem["MemTotal:"] - mem["MemAvailable:"],
        *(sum(int(d[i]) for d in disk) * 512 for i in (2, 6)),
        *(sum(int(n[i]) for n in net) for i in (0, 8)),
        *logical_reads(),
    )


def gpu_info():
    return subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=name,driver_version,memory.total",
            "--format=csv,noheader",
        ],
        text=True,
    ).strip()


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def record(data):
    (out / "meta.tmp").write_text(json.dumps(data, indent=2) + "\n")
    (out / "meta.tmp").replace(out / "meta.json")


# Measure host activity through driver exit. Uploads may continue afterward.
meta = {
    "measurement_end": "driver_exit",
    "commit": git("rev-parse", "HEAD"),
    "host": os.uname().nodename,
    "cpus": os.cpu_count(),
    "gpu": gpu_info(),
    "disks": [d.name for d in devices],
    "python": sys.version,
    "dirty": git("status", "--porcelain") != "",
}
assert not meta["dirty"]
old = set(root.glob(".viper/workspaces/*/attempt-*/control/journal.jsonl"))
with (
    (out / "gpu.csv").open("w") as g,
    (out / "host.csv").open("w") as f,
    (out / "pipeline.log").open("w") as log,
):
    sampler = subprocess.Popen(
        [
            "stdbuf",
            "-oL",
            "nvidia-smi",
            "--query-gpu=timestamp,utilization.gpu,utilization.memory,memory.used,power.draw",
            "--format=csv,noheader,nounits",
            "-lms",
            "500",
        ],
        stdout=g,
        env=dict(os.environ, TZ="UTC"),
    )
    try:
        writer = csv.writer(f)
        writer.writerow(
            [
                "time",
                "monotonic",
                "ticks",
                "busy",
                "iowait",
                "used_ram",
                "read",
                "write",
                "received",
                "sent",
            ]
            + list(groups)
        )
        writer.writerow(counters())
        meta.update(start=time.time(), start_mono=time.monotonic())
        driver = subprocess.Popen(
            [sys.executable, "scripts/run_pipeline.py"],
            stdout=log,
            stderr=subprocess.STDOUT,
            env=dict(os.environ, VIPER_PROGRESS="1", PYTHONUNBUFFERED="1"),
        )
        meta["pid"] = driver.pid
        record(meta)
        while driver.poll() is None:
            try:
                driver.wait(timeout=1)
            except subprocess.TimeoutExpired:
                writer.writerow(counters())
                f.flush()
        meta.update(
            end=time.time(), end_mono=time.monotonic(), exit_code=driver.returncode
        )
        writer.writerow(counters())
        record(meta)
    finally:
        sampler.terminate()
        sampler.wait()
journals = set(root.glob(".viper/workspaces/*/attempt-*/control/journal.jsonl")) - old
for journal in journals:
    shutil.copyfile(
        journal,
        out
        / (
            "journal.jsonl"
            if len(journals) == 1
            else journal.parents[2].name + ".jsonl"
        ),
    )
    meta["run_id"] = journal.parents[2].name
record(meta)
print(json.dumps(meta))
sys.exit(driver.returncode)
