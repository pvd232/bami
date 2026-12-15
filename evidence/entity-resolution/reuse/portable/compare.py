"""Propose integral cosine scores and challenge the compiled Lean checker."""

import hashlib
import itertools
import json
import math
import os
import struct
import subprocess
from decimal import Decimal, localcontext
from pathlib import Path
from statistics import median
from time import perf_counter_ns

import numpy as np

EXEC = Path(__file__).resolve().parent / ".lake/build/bin/checkCosine"
SIGN = 1 << 63


def bits(x):
    return int.from_bytes(struct.pack(">d", x), "big")


def coords(row):
    # Independent decode through Python's exact dyadic decomposition.
    return [
        n * ((1 << 149) // d) for n, d in (float(x).as_integer_ratio() for x in row)
    ]


def exact(d, b):
    if b == 0:
        return None
    # Find the lower significand by integer square root. Decide halfway exactly.
    t = (d * d) << 2148
    floor = math.isqrt(t // b)
    shift = max(0, floor.bit_length() - 53)
    q = floor >> shift
    diff = 4 * t - b * (((2 * q + 1) << shift) ** 2)
    return (
        (SIGN if d < 0 else 0)
        + (shift << 52)
        + q
        + int(diff > 0 or (diff == 0 and q % 2))
    )


def propose(rows, pairs):
    vectors = [coords(row) for row in rows]
    ns = [math.sumprod(x, x) for x in vectors]
    return [(math.sumprod(vectors[i], vectors[j]), ns[i] * ns[j]) for i, j in pairs]


def invoke(rows, claims):
    data = "\n".join(" ".join(map(str, row.view("<u4").tolist())) for row in rows)
    lines = [f"{i} {j} {w if w is not None else '-'}" for (i, j), w in claims]
    payload = (data + "\n\n" + "\n".join(lines) + "\n").encode()
    start = perf_counter_ns()
    result = subprocess.run(
        [str(EXEC)], input=payload, capture_output=True, check=True, timeout=60
    )
    ms = (perf_counter_ns() - start) / 1e6
    assert result.stderr == b"" and result.stdout.endswith(b"\n")
    s = result.stdout[:-1]
    assert len(s) == len(lines) and set(s) <= set(b"10")
    return [b == 49 for b in s], ms


def digest(words):
    return hashlib.sha256(b"".join(w.to_bytes(8, "big") for w in words)).hexdigest()


def fit_case():
    path = (
        Path(os.environ["BAMI_SAVED_RUN"])
        / "stages/fit_control_programs/control_programs/control_programs.npz"
    )
    assert (
        hashlib.sha256(path.read_bytes()).hexdigest()
        == "04a3cd33a7e4d409ed10d66f0ad3925ede0381767a97bf8a5aea0205673b5acf"
    )
    with np.load(path) as bank:
        rows = bank["programs"]
        keys = bank["retained_cluster_ids"].tolist()
    assert rows.shape == (19, 2000) and rows.dtype.str == "<f4" and len(set(keys)) == 19
    pairs = list(itertools.combinations(range(len(rows)), 2))
    costs = []
    for _ in range(5):
        start = perf_counter_ns()
        inputs = propose(rows, pairs)
        words = [exact(*item) for item in inputs]
        costs.append((perf_counter_ns() - start) / 1e6)
    with localcontext() as context:
        context.prec = 180
        # A separate high-precision numerical control on this fit.
        assert words == [bits(float(Decimal(d) / Decimal(b).sqrt())) for d, b in inputs]
    x = rows.astype("<f8")
    norms = [np.linalg.norm(r) for r in x]
    native = [bits(np.dot(x[i], x[j]) / (norms[i] * norms[j])) for i, j in pairs]
    n = np.sqrt(np.sum(x * x, axis=1))
    i, j = np.triu_indices(len(rows), 1)
    common = [
        bits(v)
        for v in (
            np.concatenate(
                [np.sum(v * x[k + 1 :], axis=1) for k, v in enumerate(x[:-1])]
            )
            / (n[i] * n[j])
        )
    ]
    times = []
    for _ in range(5):
        verdicts, ms = invoke(rows, list(zip(pairs, words, strict=True)))
        assert all(verdicts)
        times.append(ms)
    test = [
        native,
        common,
        [w - 1 for w in words],
        [w + 1 for w in words],
        [w ^ SIGN for w in words],
        [None] * 171,
    ]
    replies, _ = invoke(
        rows,
        [
            (pair, w)
            for proposals in test
            for pair, w in zip(pairs, proposals, strict=True)
        ],
    )
    assert replies == [
        w == expected
        for proposals in test
        for expected, w in zip(words, proposals, strict=True)
    ]
    slot = pairs.index((keys.index(13), keys.index(15)))
    return {
        "exact": digest(words),
        "native": digest(native),
        "common": digest(common),
        "native_accepted": replies[:171].count(True),
        "common_accepted": replies[171:342].count(True),
        "modified_rejected": replies[342:].count(False),
        "pair_hex": hex(words[slot]),
        "pair": struct.unpack(">d", words[slot].to_bytes(8, "big"))[0],
        "propose_ms": median(costs),
        "check_ms": median(times),
    }


def edge_cases():
    # Signed zeros, smallest subnormals, cancellation and largest finite magnitudes.
    rows = np.array(
        [
            [0, 0x80000000],
            [1, 0],
            [0x80000001, 0],
            [1, 1],
            [1, 0x80000001],
            [0x7F7FFFFF, 1],
            [1, 0xFF7FFFFF],
            [0x00800000, 0x007FFFFF],
        ],
        dtype="<u4",
    ).view("<f4")
    pairs = list(itertools.product(range(len(rows)), repeat=2))
    words = [exact(d, b) for d, b in propose(rows, pairs)]
    proposals = [
        words,
        [None] * len(words),
        [0] * len(words),
        [SIGN] * len(words),
        [0x7FF0000000000000] * len(words),
        [0x7FF8000000000000] * len(words),
        [1 << 64] * len(words),
        [0x3FF0000000000001] * len(words),
    ]
    results, _ = invoke(
        rows, [(p, w) for trial in proposals for p, w in zip(pairs, trial, strict=True)]
    )
    assert results == [
        x == y for trial in proposals for x, y in zip(words, trial, strict=True)
    ]
    for bad in [
        b"2139095040\n\n0 0 0\n",
        b"2143289344\n\n0 0 0\n",
        b"1\n2 3\n\n0 1 0\n",
        b"0\n\n0 1 1\n",
        b"4294967296\n\n0 0 0\n",
    ]:
        r = subprocess.run(
            [str(EXEC)], input=bad, check=False, capture_output=True, timeout=10
        )
        assert r.returncode and not r.stdout
    return len(results)


if __name__ == "__main__":
    print(json.dumps({"edge_verdicts": edge_cases(), **fit_case()}, indent=2))
