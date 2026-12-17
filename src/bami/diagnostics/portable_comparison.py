"""Run and reopen two independently scoped CPU evaluations of the fixed paper panel."""

from __future__ import annotations

import json
import platform
import secrets
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from viper._portable_sharing import Scope
from viper.references import FileIdentity

from bami.diagnostics import portable_panel as p
from bami.diagnostics import portable_selection as source

# The oracle was computed in an isolated interpreter without VIPER or NumPy.
ORACLE = "46a659d3e09619824778f191056d1a5687266088ec81c833dd0ec2b2593e46ef"
ROLES = ("measurement", "verification")
STATUS = "provisional-cpu"
type Record = dict[str, Any]


def _work(identity: FileIdentity) -> str:
    return source.digest(
        source.canonical([p.PANEL_ID, p.FIELDS, identity.model_dump(), ["full", "gap"]])
    )


def compare(
    left: Record, right: Record, oracle: bytes, entries: tuple[source.Entry, ...]
) -> None:
    """Require order, exact values, rounded words, sign and independent executions."""
    if (
        left["pid"] == right["pid"]
        or left["scope"]["execution"] == right["scope"]["execution"]
    ):
        raise ValueError("shared execution")
    if source.digest(oracle) != ORACLE:
        raise ValueError("unrecognized reference")
    for key in ("owner", "workload", "authorization"):
        if left["scope"][key] != right["scope"][key]:
            raise ValueError("different workload")
    for role, row in zip(ROLES, (left, right), strict=True):
        if row["route"] != "exact-cpu" or row["scope"]["purpose"] != role:
            raise ValueError("route or role")
        if len(row["rows"]) != 1978 or len(row["centers"]) != 171:
            raise ValueError("wrong panel length")
        if any(
            tuple(r[0]) != key
            or tuple(map(tuple, r[1])) != groups
            or tuple(r[2]) != p.FIELDS
            for r, (key, groups) in zip(row["rows"], entries, strict=True)
        ):
            raise ValueError("selection or field order")
        if b"".join(source.canonical(r) + b"\n" for r in row["rows"]) != oracle:
            raise ValueError("oracle mismatch")
        for mode, index, width, count in (("full", 0, 4, 4639), ("gap", 1, 1, 1978)):
            trace = row[mode]
            slots = set()
            if trace["products"] != count or len(trace["decisions"]) != len(entries):
                raise ValueError("incomplete product trace")
            for costs, winner, used in trace["decisions"]:
                if (
                    len(costs) != 2
                    or winner != index
                    or winner != costs.index(min(costs))
                    or len(used) != width
                ):
                    raise ValueError("invalid decision")
                slots.update(used)
            if slots != set(range(count)):
                raise ValueError("missing products")

    def payload(row: Record) -> bytes:
        return source.canonical(
            {k: v for k, v in row.items() if k not in ("scope", "pid")}
        )

    if payload(left) != payload(right):
        raise ValueError("different worker outputs")


def reopen(
    data: Path,
    directory: Path,
    receipt_sha: str,
    checker: Path,
    probe: Path,
    *,
    status: str = STATUS,
) -> Record:
    """Anchor the receipt outside its directory and recheck every loaded record."""
    if status != STATUS:
        raise ValueError("provisional CPU evidence only")
    receipt = (directory / "receipt.json").read_bytes()
    if source.digest(receipt) != receipt_sha:
        raise ValueError("receipt changed")
    metadata = json.loads(receipt)
    identity = FileIdentity.from_bytes(checker.read_bytes())
    if (
        identity.model_dump() != metadata["checker"]
        or FileIdentity.from_bytes(probe.read_bytes()).model_dump() != metadata["probe"]
    ):
        raise ValueError("changed checker")
    panel = source.recover_panel(data)
    if panel.fingerprint() != p.PANEL_ID:
        raise ValueError("wrong panel")
    files = {
        name: (directory / name).read_bytes()
        for name in ("measurement.json", "verification.json", "reference.jsonl")
    }
    if {k: source.digest(v) for k, v in files.items()} != metadata["files"]:
        raise ValueError("changed records")
    a, b = (json.loads(files[role + ".json"]) for role in ROLES)
    if [a["scope"], b["scope"]] != metadata["scope"] or a["scope"]["workload"] != _work(
        identity
    ):
        raise ValueError("stale workload")
    compare(a, b, files["reference.jsonl"], panel.entries)
    raw = (data / source.FIT).read_bytes()
    if source.digest(raw) != source.PINS[source.FIT]:
        raise ValueError("changed fit")
    p.verify_centers(
        raw, probe, list(map(tuple, a["centers"])), list(map(tuple, b["centers"]))
    )
    return a


def launch(data: Path, directory: Path, checker: Path, probe: Path) -> str:
    """Run two new interpreters. Write the receipt last after the comparison passes."""
    identity = FileIdentity.from_bytes(checker.read_bytes())
    oracle = (directory / "reference.jsonl").read_bytes()
    if source.digest(oracle) != ORACLE:
        raise ValueError("reference")
    owner, grant = secrets.token_hex(16), secrets.token_hex(32)

    def worker(role: str) -> bytes:
        scope = Scope(owner, _work(identity), grant, role, secrets.token_hex(16))
        request = source.canonical([vars(scope), identity.model_dump()])
        cmd = [
            sys.executable,
            "-m",
            "bami.diagnostics.portable_comparison",
            str(data),
            str(checker),
        ]
        with subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE
        ) as proc:
            raw, _ = proc.communicate(request)
            if proc.returncode:
                raise RuntimeError(role)
            result = json.loads(raw)
            if result["scope"] != vars(scope) or result["pid"] != proc.pid:
                raise ValueError("unexpected execution")
        return raw

    with ThreadPoolExecutor(2) as pool:
        blobs = dict(
            zip(
                ("measurement.json", "verification.json"),
                pool.map(worker, ROLES),
                strict=True,
            )
        )
    a, b = map(json.loads, blobs.values())
    compare(a, b, oracle, source.recover_panel(data).entries)
    p.verify_centers(
        (data / source.FIT).read_bytes(),
        probe,
        list(map(tuple, a["centers"])),
        list(map(tuple, b["centers"])),
    )
    hashes = {"reference.jsonl": ORACLE}
    for name, raw in blobs.items():
        with (directory / name).open("xb") as stream:
            stream.write(raw)
        hashes[name] = source.digest(raw)
    receipt = source.canonical(
        {
            "host": platform.system(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "checker": identity.model_dump(),
            "probe": FileIdentity.from_bytes(probe.read_bytes()).model_dump(),
            "files": hashes,
            "scope": [a["scope"], b["scope"]],
        }
    )
    with (directory / "receipt.json").open("xb") as stream:
        stream.write(receipt)
    return source.digest(receipt)


if __name__ == "__main__":
    data, checker = map(Path, sys.argv[1:])
    scope, expected = json.load(sys.stdin.buffer)
    identity = FileIdentity.from_bytes(checker.read_bytes())
    if identity.model_dump() != expected or scope["workload"] != _work(identity):
        raise ValueError("worker identity")
    sys.stdout.buffer.write(
        source.canonical(p.measure(data, checker, identity, Scope(**scope)))
    )
