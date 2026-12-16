"""Private independent saved-fit arithmetic. Run with python -I -S portable_reference.py INPUTS."""

import ast
import csv
import hashlib
import io
import json
import struct
import sys
from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from itertools import combinations
from pathlib import Path
from zipfile import ZipFile

PINS = {
    "fit-metadata.tgz": "5f5ee29a9322c2c9435a336cce901d8fed08663ff992b87fe918fb65fc636343",
    "control_programs.npz": "04a3cd33a7e4d409ed10d66f0ad3925ede0381767a97bf8a5aea0205673b5acf",
    "program-pairs.csv": "717268ede0d32478bcbf42f3bf6c3cef1c7d7916089437eadf96f50ca7a08e65",
    "restart-comparisons.csv": "cc291effaa5663eefca141e048e9d1ce2a29dbf9021342136a36579850166e16",
}
FIELDS = (
    "a_r_a_s",
    "b_r_b_s",
    "a_r_b_s",
    "b_r_a_s",
    "same",
    "swapped",
    "same_minus_swapped",
)
ROLES = ("a_r", "b_r", "a_s", "b_s")
SENTINEL = (13, 15, 5, 7)
type Key = tuple[int, int, int, int]
type Group = tuple[int, ...]
type Groups = tuple[Group, Group, Group, Group]


def pinned(root: Path, name: str) -> bytes:
    """Read a complete private input and check its SHA-256 before decoding."""
    raw = (root / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[name]:
        raise ValueError(f"source mismatch {name}")
    return raw


def archive(root: Path, name: str) -> list[dict[str, str]]:
    """Decode a pinned UTF-8 table in file order."""
    return list(csv.DictReader(io.StringIO(pinned(root, name).decode(), newline="")))


def npy(z: ZipFile, name: str, dtype: str, shape: tuple[int, ...]) -> bytes:
    """Validate the version, dtype, layout and shape of a pinned array."""
    raw = z.read(name + ".npy")
    offset = 10 + int.from_bytes(raw[8:10], "little")
    if raw[:8] != b"\x93NUMPY\x01\x00" or ast.literal_eval(
        raw[10:offset].decode().strip()
    ) != {"descr": dtype, "shape": shape, "fortran_order": False}:
        raise ValueError(name)
    return raw[offset:]


@dataclass(frozen=True)
class Source:
    """Preserve raw rows, labels, gene order and the independently enumerated panel."""

    rows: tuple[bytes, ...]
    labels: tuple[int, ...]
    genes: tuple[str, ...]
    entries: tuple[tuple[Key, Groups], ...]


def source(root: Path) -> Source:
    """Scan every restart pair and reconcile keys and counts with the archive."""
    pinned(root, "fit-metadata.tgz")
    with ZipFile(io.BytesIO(pinned(root, "control_programs.npz"))) as z:
        labels = struct.unpack("<360i", npy(z, "cluster_assignments", "<i4", (12, 30)))
        data = npy(z, "normalized_restart_programs", "<f4", (12, 30, 2000))
        axis = npy(z, "gene_ids", "<U15", (2000,))
    genes = tuple(
        x.decode("utf-32-le").rstrip("\0") for (x,) in struct.iter_unpack("60s", axis)
    )
    rows = tuple(x for (x,) in struct.iter_unpack("8000s", data))
    pairs = [
        (int(p["program_a"]), int(p["program_b"]))
        for p in archive(root, "program-pairs.csv")
    ]
    if (
        len(rows) != 360
        or len(genes) != len(set(genes))
        or len(genes) != 2000
        or len(set(pairs)) != 51
        or len(pairs) != 51
    ):
        raise ValueError("panel dimensions")

    def group(t: int, p: int) -> Group:
        return tuple(i for i in range(30 * t - 30, 30 * t) if labels[i] == p)

    entries: list[tuple[Key, Groups]] = []
    for a, b in pairs:
        for r, s in combinations(range(1, 13), 2):
            groups = (group(r, a), group(r, b), group(s, a), group(s, b))
            if all(groups):
                entries.append(((a, b, r, s), groups))
    if len(entries) != 1978 or len(dict(entries)) != 1978:
        raise ValueError("key coverage")
    for (key, groups), old in zip(
        entries, archive(root, "restart-comparisons.csv"), strict=True
    ):
        if key != tuple(
            int(old[f])
            for f in ("program_a", "program_b", "restart_r_1based", "restart_s_1based")
        ) or tuple(map(len, groups)) != tuple(
            int(old["candidates_" + r]) for r in ROLES
        ):
            raise ValueError(f"archived selection {key}")
    return Source(rows, labels, genes, tuple(entries))


def units(w: int) -> int:
    """Signed integer in units of 2^-149."""
    if type(w) is not int or not 0 <= w < 1 << 32 or (w >> 23) & 255 == 255:
        raise ValueError("finite binary32 required")
    e = (w >> 23) & 255
    return (-1 if w >> 31 else 1) * ((w & 0x7FFFFF) + (1 << 23 if e else 0)) << max(
        0, e - 1
    )


def encode(x: Fraction) -> int:
    """Round the exact magnitude to the nearest even significand, including carry."""
    if not x:
        return 0
    n, d = abs(x.numerator), x.denominator
    k = n.bit_length() - d.bit_length()
    k -= int(n << max(-k, 0) < d << max(k, 0))
    k = max(-1022, k)
    q, r = divmod(n << max(0, 52 - k), b := d << max(0, k - 52))
    q += int(2 * r > b or (2 * r == b and q % 2 == 1))
    word = ((k + 1022) << 52) + q
    if word >= 0x7FF0000000000000:
        raise OverflowError("binary64")
    return word | (int(x < 0) << 63)


def decoded(word: int) -> Fraction:
    """Recover the exact rational represented by a finite binary64 word."""
    e = (word >> 52) & 2047
    if e == 2047 or not 0 <= word < 1 << 64:
        raise ValueError("binary64")
    m = (word % (1 << 52)) + (1 << 52 if e else 0)
    return (-1 if word >> 63 else 1) * m * Fraction(2) ** (max(1, e) - 1075)


@dataclass(frozen=True)
class Record:
    """Keep all seven results and the separate premature-rounding diagnostic."""

    key: Key
    groups: Groups
    exact: tuple[Fraction, ...]
    words: tuple[int, ...]
    sign: int
    shortcut: int

    def wire(self) -> bytes:
        """Emit one canonical JSON line with reduced fractions and fixed-width words."""
        return (
            json.dumps(
                [
                    self.key,
                    self.groups,
                    FIELDS,
                    [str(v) for v in self.exact],
                    [f"{w:016x}" for w in self.words],
                    self.sign,
                    f"{self.shortcut:016x}",
                ],
                separators=(",", ":"),
            ).encode()
            + b"\n"
        )


class Arithmetic:
    """Accumulate exact integer coordinates before dividing by both group sizes."""

    def __init__(self, src: Source):
        @cache
        def sums(g: Group) -> tuple[int, ...]:
            if not g or any(i < 0 or i >= len(src.rows) for i in g):
                raise ValueError("group")
            return tuple(
                map(
                    sum,
                    zip(
                        *(map(units, struct.unpack("<2000I", src.rows[i])) for i in g),
                        strict=True,
                    ),
                )
            )

        @cache
        def dot(g: Group, h: Group) -> Fraction:
            return Fraction(
                sum(a * b for a, b in zip(sums(g), sums(h), strict=True)),
                len(g) * len(h) << 298,
            )

        self.dot = dot

    def record(self, key: Key, groups: Groups) -> Record:
        """Compute assignment scores and classify their exact difference before encoding."""
        a, b, c, d = groups
        x, y, z, w = self.dot(a, c), self.dot(b, d), self.dot(a, d), self.dot(b, c)
        same, swap = (x + y) / 2, (z + w) / 2
        gap = same - swap
        sign = int(gap > 0) - int(gap < 0)
        exact = (x, y, z, w, same, swap, gap)
        words = tuple(map(encode, exact))
        return Record(
            key,
            groups,
            exact,
            words,
            sign,
            encode(decoded(words[4]) - decoded(words[5])),
        )


def reference(src: Source) -> tuple[Record, ...]:
    """Require the complete panel, sign totals, discrepancy count and pinned sentinel."""
    calc = Arithmetic(src)
    rows = tuple(calc.record(k, g) for k, g in src.entries)
    (sample,) = [r for r in rows if r.key == SENTINEL]
    if (sample.words[-1], sample.shortcut) != (0x3FB705674BE9F9FF, 0x3FB705674BE9FA00):
        raise ValueError(f"rounding sentinel {sample}")
    if (
        len(rows),
        sum(r.sign > 0 for r in rows),
        sum(r.sign < 0 for r in rows),
        sum(r.words[-1] != r.shortcut for r in rows),
    ) != (1978, 1937, 41, 1616):
        raise ValueError("reference totals")
    return rows


def verify(src: Source, proposal: bytes) -> None:
    """Recompute every byte and reject trailing evidence."""
    lines = io.BytesIO(proposal)
    for r in reference(src):
        if r.wire() != lines.readline():
            raise ValueError(f"reference mismatch {r.key}")
    if lines.read(1):
        raise ValueError("extra row")


def isolated() -> None:
    """Require an isolated interpreter with standard-library dependencies only."""
    if not (sys.flags.isolated and sys.flags.no_site) or any(
        n.partition(".")[0]
        not in sys.stdlib_module_names
        | {"__main__", "builtins", "_frozen_importlib", "_frozen_importlib_external"}
        for n in sys.modules
    ):
        raise RuntimeError("independent interpreter required")


if __name__ == "__main__":
    isolated()
    result = reference(source(Path(sys.argv[1])))
    isolated()
    sys.stdout.buffer.writelines(r.wire() for r in result)
