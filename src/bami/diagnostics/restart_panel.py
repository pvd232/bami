"""Reconstruct PM-05 from the three archived files and original producer records."""

import csv
import json
import tarfile
from collections.abc import Mapping
from dataclasses import dataclass, field
from hashlib import sha256
from io import BytesIO, StringIO
from itertools import combinations
from pathlib import Path
from types import MappingProxyType

import numpy as np
import yaml

RUN = "01M9T4BSFRVMK5YZMV0935DDT6"
ROOT = f"experiments/bami_preparation/runs/baseline/{RUN}"
STAGE = "fit_control_programs"
OUTPUT = "control_programs"
FIT = "control_programs.npz"
ARTIFACT = f"{ROOT}/artifacts/{STAGE}/{OUTPUT}/{FIT}"
PAIRS = "program-pairs.csv"
COMPARISONS = "restart-comparisons.csv"
PINS = {
    FIT: "04a3cd33a7e4d409ed10d66f0ad3925ede0381767a97bf8a5aea0205673b5acf",
    PAIRS: "717268ede0d32478bcbf42f3bf6c3cef1c7d7916089437eadf96f50ca7a08e65",
    COMPARISONS: "cc291effaa5663eefca141e048e9d1ce2a29dbf9021342136a36579850166e16",
}
JOB = "cf1cdc8b654240d717201594e0d8cd8264a4b98928f4dfc3b9a62c04af5cf763"
ATTEMPT = "38147299d60b6e771282a704727fe9e42a2d21115a59bdcd4bf6e7d77231004f"
PUBLICATION = "2b4b543037363aa0a04f6d4f679ac3a3722782e57a365de60593fc93a4f00b14"
TENSOR = "normalized_restart_programs"
ASSIGNMENTS = "cluster_assignments"
FIT_PANEL = "2a5e2e0f017385bc39a9a3b5fa762c91b2a403cfb1732e2e8a1de4e63417efa2"
ROLES = ("a_r", "b_r", "a_s", "b_s")
type Key = tuple[int, int, int, int]
type Pair = tuple[int, int]
type Group = tuple[int, ...]
type Entry = tuple[Key, tuple[Group, ...]]


def canonical(value: object) -> bytes:
    """Encode an ordered selection as compact JSON with sorted object keys."""
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode()


def digest(raw: bytes) -> str:
    """Identify the exact supplied bytes with SHA-256."""
    return sha256(raw).hexdigest()


def _pin(raw: bytes, expected: str, name: str) -> bytes:
    if digest(raw) != expected:
        raise ValueError(f"{name} digest mismatch")
    return raw


def producer(inputs: Path, payload: bytes) -> tuple[str, bytes]:
    """Read regular members in memory and reconcile both copies of the inventory."""
    path = f"gpu/{ROOT}/attempts/1/resolved.yaml"
    job = f"gpu/.viper/publications/7863b59013ca4b9492fab5b1c4f4d8f3/jobs/{JOB}.json"
    records: dict[str, bytes] = {}
    with tarfile.open(inputs / "fit-metadata.tgz", "r:gz") as archive:
        for member in archive:
            if (
                member.name in records
                or member.name not in (path, job)
                or not member.isfile()
                or member.size > 16384
            ):
                raise ValueError("unexpected producer record")
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError("missing producer bytes")
            records[member.name] = stream.read()
    if records.keys() != {path, job}:
        raise ValueError("incomplete producer records")
    attempt = yaml.safe_load(_pin(records[path], ATTEMPT, "attempt"))
    publication = json.loads(_pin(records[job], PUBLICATION, "publication"))
    (stage,) = [s for s in attempt["resolved_stages"] if s["stage_id"] == STAGE]
    (copy,) = publication["copies"]
    inventory = publication["inventory"]
    snapshot = stage["snapshot"]
    spec = stage["resolved_spec"]
    files = [{"path": ARTIFACT, "bytes": len(payload), "sha256": digest(payload)}, spec]
    expected, published = copy["expected"], copy["published"]
    if not (
        attempt["attempt_id"] == 1
        and attempt["status"] == "succeeded"
        and publication["status"] == "complete"
        and publication["error"] is None
        and digest(canonical(snapshot)) == JOB
        and snapshot == inventory["source"] == copy["source"]
        and snapshot["commit"] == published["revision"] == expected["revision"]
        and published["owner"] == expected["owner"]
        and published["workspace"] == expected["workspace"]
        and spec["path"] == f"{ROOT}/stages/{STAGE}/resolved.yaml"
        and files
        == inventory["source_files"]
        == copy["source_files"]
        == expected["files"]
        and len(payload) == 4863170
    ):
        raise ValueError("producer or output inventory mismatch")
    return digest(canonical(inventory)), records[job]


@dataclass(frozen=True, slots=True)
class Panel:
    """Groups index the full row-major source table, retaining every role and use."""

    identity: str
    genes: tuple[str, ...]
    labels: tuple[int, ...]
    bits: tuple[bytes, ...]
    pairs: tuple[Pair, ...]
    entries: tuple[Entry, ...]
    _index: Mapping[Key, tuple[Group, ...]] | None = field(
        default=None, init=False, compare=False, repr=False
    )

    def restart_groups(self, *, programs: Pair, restarts: Pair):
        """Bind each program and original restart to its authorized row positions."""
        from viper import metrics

        key = (*programs, *restarts)
        if (
            len(programs) != 2
            or len(restarts) != 2
            or any(type(x) is not int for x in key)
        ):
            raise ValueError("expected integer program and restart identifiers")
        # Only recovered panels carry the read-only index. Modified copies
        # must establish their own authorization, even for a previously seen key.
        if self._index is None:
            if self.fingerprint() != FIT_PANEL:
                raise ValueError("unauthorized restart panel")
            members = dict(self.entries)[key]
        else:
            members = self._index[key]
        return metrics.select_rows(
            self.bits,
            columns=self.genes,
            selections=dict(zip(ROLES, members, strict=True)),
            source=canonical([json.loads(self.identity), list(key)]).decode(),
        )

    def fingerprint(self) -> str:
        """Commit to the source identity, ordered rows, panel and every selected occurrence."""
        return digest(
            canonical(
                [
                    self.identity,
                    self.genes,
                    self.labels,
                    [digest(row) for row in self.bits],
                    self.pairs,
                    self.entries,
                ]
            )
        )


def enumerate_entries(
    labels: tuple[int, ...], pairs: tuple[Pair, ...], width: int
) -> tuple[Entry, ...]:
    """Bucket zero-based positions once, then intersect one-based restart sets."""
    by_label: dict[int, dict[int, list[int]]] = {}
    for index, label in enumerate(labels):
        by_label.setdefault(label, {}).setdefault(index // width + 1, []).append(index)
    entries: list[Entry] = []
    for a, b in pairs:
        left, right = by_label.get(a, {}), by_label.get(b, {})
        for r, s in combinations(sorted(left.keys() & right.keys()), 2):
            groups = tuple(tuple(g) for g in (left[r], right[r], left[s], right[s]))
            entries.append(((a, b, r, s), groups))
    return tuple(entries)


def _records(raw: bytes) -> list[dict[str, str]]:
    return list(csv.DictReader(StringIO(raw.decode("utf-8"), newline="")))


def _pair(row: dict[str, str]) -> Pair:
    return int(row["program_a"]), int(row["program_b"])


def recover_panel(inputs: Path) -> Panel:
    """Verify the producer before decoding any array. Use the CSV only as a cross-check."""
    raw = {
        name: _pin((inputs / name).read_bytes(), pin, name)
        for name, pin in PINS.items()
    }
    inventory, _ = producer(inputs, raw[FIT])
    pairs = tuple(map(_pair, _records(raw[PAIRS])))
    with np.load(BytesIO(raw[FIT]), allow_pickle=False) as fit:
        matrix, tensor = fit[ASSIGNMENTS], fit[TENSOR]
        axis, retained = fit["gene_ids"], fit["retained_cluster_ids"]
        if not (
            matrix.shape == (12, 30)
            and matrix.dtype.str == "<i4"
            and tensor.shape == (12, 30, 2000)
            and tensor.dtype.str == "<f4"
            and np.isfinite(tensor).all()
            and axis.shape == (2000,)
            and axis.dtype.str == "<U15"
            and len(set(axis)) == 2000
            and retained.shape == (19,)
            and retained.dtype.str == "<i4"
            and len(set(retained)) == 19
            and len(set(pairs)) == len(pairs) == 51
            and all(a != b and a in retained and b in retained for a, b in pairs)
        ):
            raise ValueError("fit interpretation or panel mismatch")
        genes = tuple(str(x) for x in axis)
        labels = tuple(int(x) for x in matrix.flat)
        bits = tuple(row.tobytes() for row in tensor.reshape(360, 2000))
    entries = enumerate_entries(labels, pairs, 30)
    if len(entries) != 1978 or len(dict(entries)) != 1978:
        raise ValueError("comparison coverage")
    for (key, groups), row in zip(entries, _records(raw[COMPARISONS]), strict=True):
        archived = (
            *_pair(row),
            int(row["restart_r_1based"]),
            int(row["restart_s_1based"]),
        )
        counts = tuple(int(row[f"candidates_{role}"]) for role in ROLES)
        if key != archived or tuple(map(len, groups)) != counts:
            raise ValueError(f"archived key or count mismatch at {key}")
    if tuple(map(len, dict(entries)[13, 15, 5, 6])) != (2, 2, 1, 1):
        raise ValueError("reference multiplicity mismatch")
    identity = canonical(
        {
            "run": RUN,
            "attempt": 1,
            "stage": STAGE,
            "output": OUTPUT,
            "artifact": ARTIFACT,
            "pins": PINS,
            "attempt_sha256": ATTEMPT,
            "publication_sha256": PUBLICATION,
            "snapshot_sha256": JOB,
            "inventory_sha256": inventory,
            "assignment_sha256": digest(matrix.tobytes()),
            "interpretation": [
                1,
                TENSOR,
                "<f4",
                [12, 30, 2000],
                ASSIGNMENTS,
                "<i4",
                [12, 30],
                "gene_ids",
                "<U15",
                "C",
                "restart-1based",
                "mean-axis0-no-rescale",
            ],
        }
    ).decode()
    panel = Panel(identity, genes, labels, bits, pairs, entries)
    if panel.fingerprint() != FIT_PANEL:
        raise ValueError("unauthorized restart panel")
    object.__setattr__(panel, "_index", MappingProxyType(dict(entries)))
    return panel


def verify_selection(inputs: Path, proposed: Panel) -> Panel:
    """Return only the independently reconstructed source after exact comparison."""
    expected = recover_panel(inputs)
    if (
        type(proposed) is not Panel
        or proposed != expected
        or proposed.fingerprint() != expected.fingerprint()
    ):
        raise ValueError("source or ordered membership mismatch")
    return expected


def lean_decision(inputs: Path, proposed: Panel) -> bool:
    """Feed the pinned table and proposed local references to the proved procedure."""
    import subprocess

    src = recover_panel(inputs)

    def table(p: Panel) -> tuple[str, tuple[str, ...], tuple[int, ...], list[str]]:
        return p.identity, p.genes, p.labels, [x.hex() for x in p.bits]

    original = table(src)
    submission = table(proposed)
    if canonical(src.pairs) != canonical(proposed.pairs):
        return False
    request = [
        original,
        src.pairs,
        None if canonical(original) == canonical(submission) else submission,
        proposed.entries,
    ]
    result = subprocess.run(
        ["lake", "env", "lean", "--run", "Replay.lean"],
        cwd=Path(__file__).resolve().parents[3] / "lean",
        input=canonical(request),
        check=False,
        capture_output=True,
        timeout=120,
    )
    if not result.stderr and (result.returncode, result.stdout) in (
        (0, b"true\n"),
        (1, b"false\n"),
    ):
        return result.returncode == 0
    raise RuntimeError(
        f"Lean replay failed {result.returncode}: {result.stderr[:500]!r} {result.stdout[:500]!r}"
    )
