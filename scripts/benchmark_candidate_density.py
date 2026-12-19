"""Benchmark independently checked candidate density on a published revision.

From the clean checkout with its Python environment available:

    python scripts/benchmark_candidate_density.py --remote-ref refs/heads/research/cnmf-ablation-plan --output /tmp/density-benchmark.json
"""

import argparse
import hashlib
import json
import platform
import subprocess
from math import sumprod
from pathlib import Path
from statistics import median
from time import perf_counter
from typing import Literal

import numpy as np
import torch
from numpy.typing import NDArray
from viper._lean_replay import verify

from bami.diagnostics.candidate_density import (
    CandidateDensity,
    Neighbor,
    density_scores,
    distance_bounds,
)
from bami.diagnostics.portable_reference import units
from bami.diagnostics.restart_similarity import mean

ROOT = Path(__file__).resolve().parents[1]
SCREENINGS = ("coordinate", "dot")
TRANSPORTS = ("json", "binary")


def git(*args: str) -> str:
    """Read Git state from the benchmark checkout."""
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def bank() -> NDArray[np.float32]:
    """Generate a deterministic 12 × 30 × 2000 synthetic bank."""
    h = np.random.default_rng(42).random((12, 30, 2000), dtype=np.float32)
    h /= np.linalg.norm(h, axis=2, keepdims=True)
    h[0, 1] = h[0, 0]
    h[0, 2] = np.nextafter(h[0, 0], np.float32(np.inf))
    return h


def exhaustive(
    programs: NDArray[np.float32], count: int
) -> tuple[CandidateDensity, ...]:
    r"""Compute every q_ij = sum_b (u_ib-u_jb)^2 exactly.

    Return the same ordered neighbor identities and density enclosures
    using integer arithmetic over the full candidate inventory.
    """
    r, k, p = programs.shape
    n = r * k
    coords = tuple(
        tuple(units(int(w)) for w in row) for row in programs.reshape(n, p).view("<u4")
    )
    norms = tuple(int(sumprod(row, row)) for row in coords)
    rows: list[list[Neighbor]] = [[] for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            d = norms[i] + norms[j] - 2 * int(sumprod(coords[i], coords[j]))
            rows[i].append(Neighbor(j, d))
            rows[j].append(Neighbor(i, d))
    result = []
    for i, row in enumerate(rows):
        near = tuple(sorted(row, key=lambda v: (v.squared_units, v.index))[:count])
        result.append(
            CandidateDensity(
                i, near, mean(distance_bounds(v.squared_units) for v in near)
            )
        )
    return tuple(result)


def digest(scores: tuple[CandidateDensity, ...]) -> str:
    """Bind candidate identities, exact squared distances and intervals."""
    payload = [
        [
            row.candidate,
            [[v.index, str(v.squared_units)] for v in row.neighbors],
            str(row.density.lower),
            str(row.density.upper),
        ]
        for row in scores
    ]
    encoded = json.dumps(payload, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--remote-ref", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()
    if args.repetitions < 1:
        raise ValueError("Expected at least one repetition")

    # 1. Require the exact published source revision and clean checkout.
    rev = git("rev-parse", "HEAD")
    if git("status", "--porcelain", "--untracked-files=no"):
        raise RuntimeError("Tracked source changed")
    published = git("ls-remote", "origin", args.remote_ref).split()
    if len(published) != 2 or published[0] != rev:
        raise RuntimeError("Expected checkout at the exact published revision")

    # 2. Replay the proof modules together through VIPER's Lean executor.
    verify(
        ROOT / "lean",
        [
            "Bami.Certification.Reference",
            "Bami.Certification.Selection",
            "Bami.Metrics.Cosine",
            "Bami.Metrics.CandidateDensity",
            "Bami.Metrics.CandidateDensityScreen",
        ],
        targets=("candidateDensity",),
        verbose=False,
    )
    print("KERNEL_REPLAY_OK", rev, flush=True)

    # 3. Test both verifier branches against a small exhaustive bank, including
    # ties and coefficients beyond the word-accumulator cap.
    tiny = np.asarray(
        [[[1, 0, 0], [1, 0, 0]], [[0, 1, 0], [0, 0, 1]], [[3, 0, 0], [0, 3, 0]]],
        dtype=np.float32,
    )
    expected_tiny = exhaustive(tiny, 2)
    for mode in SCREENINGS:
        for wire in TRANSPORTS:
            result = density_scores(
                tiny, 2, device="cuda", screening=mode, transport=wire
            )
            if result != expected_tiny:
                raise ArithmeticError("Tiny bank replay disagrees")

    # 4. Warm the GPU outside the timing window; build the paired synthetic bank.
    torch.cuda.init()
    a = torch.ones((64, 64), device="cuda", dtype=torch.float64)
    _ = a @ a
    torch.cuda.synchronize()
    h = bank()
    cases: tuple[
        tuple[Literal["coordinate", "dot"], Literal["json", "binary"]], ...
    ] = (
        ("coordinate", "json"),
        ("dot", "json"),
        ("dot", "binary"),
        ("coordinate", "binary"),
    )
    timings: dict[str, list[float]] = {f"{mode}_{wire}": [] for mode, wire in cases}
    reference: tuple[CandidateDensity, ...] | None = None

    # 5. Alternate the case order to reduce systematic warm-up bias.
    for i in range(args.repetitions):
        order = cases if i % 2 == 0 else cases[::-1]
        for mode, wire in order:
            start = perf_counter()
            scores = density_scores(h, 3, device="cuda", screening=mode, transport=wire)
            elapsed = perf_counter() - start
            if reference is None:
                reference = scores
            elif scores != reference:
                raise ArithmeticError("Certified implementations disagree")
            key = f"{mode}_{wire}"
            timings[key].append(elapsed)
            print(f"{key}: {elapsed:.6f}s", flush=True)

    # 6. Independently recover all 64,620 pairwise distances.
    start = perf_counter()
    full = exhaustive(h, 3)
    full_elapsed = perf_counter() - start
    if reference != full:
        raise ArithmeticError("Exhaustive reference disagrees")
    print(f"exhaustive_python: {full_elapsed:.6f}s", flush=True)

    # 7. Bind measured results to the immutable source and input.
    if git("rev-parse", "HEAD") != rev or git(
        "status", "--porcelain", "--untracked-files=no"
    ):
        raise RuntimeError("Source changed during the benchmark")
    report = {
        "revision": rev,
        "remote_ref": args.remote_ref,
        "shape": list(h.shape),
        "seed": 42,
        "neighborhood_size": 3,
        "input_sha256": hashlib.sha256(h.tobytes()).hexdigest(),
        "result_sha256": digest(full),
        "gpu": torch.cuda.get_device_name(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "torch": torch.__version__,
        "lean_kernel_replay": "passed",
        "output_agreement": "exact",
        "timings_seconds": timings,
        "median_seconds": {name: median(x) for name, x in timings.items()},
        "exhaustive_python_seconds": full_elapsed,
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
