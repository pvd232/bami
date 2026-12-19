"""Benchmark exact CUDA Lloyd centroids against matched CPU and Mantra starts.

From the repository root (after compiling the checked-in Lean executable):

    uv run --locked python scripts/benchmark_exact_kmeans.py --bank inputs/control_programs.npz --legacy-source /tmp/mantra-kmeans-original-2c2b46b0.py --remote-ref refs/heads/research/cnmf-ablation-plan --output /tmp/kmeans-benchmark.json
"""

import argparse
import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path
from statistics import median
from time import perf_counter
from typing import Protocol, cast

import numpy as np
import torch
from numpy.typing import NDArray
from sklearn.cluster import KMeans, kmeans_plusplus
from sklearn.metrics import adjusted_rand_score
from viper._lean_replay import verify

from bami.diagnostics.exact_kmeans import (
    ExactKMeansResult,
    PackedCandidates,
    certify_kmeans,
    exact_kmeans,
)
from bami.diagnostics.portable_reference import units

ROOT = Path(__file__).resolve().parents[1]
LEGACY_SHA = "2c2b46b003b74ba789961d7cea016adfc29c93fe48c389482ea3281bb90fac93"


class LegacyFit(Protocol):
    cluster_centers_: torch.Tensor | None
    n_iter_: int

    def fit(
        self, x: torch.Tensor, init_centers: torch.Tensor | None = None
    ) -> LegacyFit: ...


class LegacyFactory(Protocol):
    def __call__(
        self, n_clusters: int, max_iter: int = 10, tol: float = 1e-4
    ) -> LegacyFit: ...


class LegacyModule(Protocol):
    KMeansSingularity: LegacyFactory

    def kmeans_assign_triton(
        self, x: torch.Tensor, centers: torch.Tensor
    ) -> tuple[torch.Tensor, torch.Tensor]: ...


def legacy_module(path: Path) -> LegacyModule:
    """Load the exact version of Mantra's original Triton comparator."""
    if hashlib.sha256(path.read_bytes()).hexdigest() != LEGACY_SHA:
        raise ValueError("Unexpected Mantra source hash")
    spec = importlib.util.spec_from_file_location("mantra_kmeans_reference", path)
    if spec is None or spec.loader is None:
        raise ImportError("Cannot load Mantra comparator")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return cast(LegacyModule, mod)


def git(*args: str) -> str:
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def round_word(s: int, count: int) -> int:
    """Independent integer rounding reference for the nonnegative mean."""
    if s == 0:
        return 0
    bit = s.bit_length() - count.bit_length()
    if bit >= 0 and s < count << bit:
        bit -= 1
    shift = max(0, bit - 23)
    divisor = count << shift
    m, r = divmod(s, divisor)
    m += int(2 * r > divisor or (2 * r == divisor and m % 2 == 1))
    if m == 1 << 24:
        m >>= 1
        shift += 1
    return m if m < 1 << 23 else ((shift + 1) << 23) | (m - (1 << 23))


def check_rounding() -> None:
    """Exercise zero, subnormal, exact ties and maximal finite operands."""
    cases = np.asarray(
        [[0, 1, 2, 0x3F800000, 0x7F7FFFFF], [1, 2, 3, 0x3F800001, 0x7F7FFFFF]],
        dtype=np.uint32,
    )
    x = torch.from_numpy(cases.view(np.float32)).cuda()
    labels = torch.zeros(2, dtype=torch.int64, device="cuda")
    centers, _ = PackedCandidates.prepare(x).centers(labels, 1)
    expected = np.asarray(
        [
            round_word(sum(units(int(w)) for w in cases[:, b]), 2)
            for b in range(cases.shape[1])
        ],
        dtype=np.uint32,
    )
    if not np.array_equal(centers.cpu().numpy().view(np.uint32)[0], expected):
        raise ArithmeticError("GPU rounding disagrees with scalar reference")
    r = ExactKMeansResult(labels, centers, torch.zeros((), device=x.device), 1)
    certify_kmeans(x, r)
    print("ROUNDING_BOUNDARY_AND_LEAN_CHECKS_OK", flush=True)


def objective(
    x: NDArray[np.float32], centers: NDArray[np.float32], labels: NDArray[np.int64]
) -> float:
    """Measure every backend on the same direct binary64 squared distances."""
    residuals = x.astype(np.float64) - centers[labels].astype(np.float64)
    return float(np.sum(residuals * residuals, dtype=np.float64))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bank", required=True, type=Path)
    parser.add_argument("--legacy-source", required=True, type=Path)
    parser.add_argument("--remote-ref", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--starts", type=int, default=10)
    args = parser.parse_args()
    rev = git("rev-parse", "HEAD")
    if git("status", "--porcelain", "--untracked-files=no"):
        raise RuntimeError("Benchmark requires a clean source revision")
    remote = git("ls-remote", "origin", args.remote_ref).split()
    if len(remote) != 2 or remote[0] != rev:
        raise RuntimeError("Benchmark revision must be published before execution")
    verify(
        ROOT / "lean",
        [
            "Bami.Certification.Reference",
            "Bami.Certification.Selection",
            "Bami.Metrics.Cosine",
            "Bami.Metrics.CandidateDensity",
            "Bami.Metrics.CandidateDensityScreen",
            "Bami.Metrics.ExactKMeans",
        ],
        targets=("exactKMeans",),
        verbose=False,
    )
    print("KERNEL_REPLAY_OK", rev, flush=True)
    old = legacy_module(args.legacy_source)
    check_rounding()
    bank_hash = hashlib.sha256(args.bank.read_bytes()).hexdigest()
    with np.load(args.bank, allow_pickle=False) as archive:
        x = np.ascontiguousarray(
            archive["normalized_restart_programs"].reshape(-1, 2000), dtype=np.float32
        )
        archived_labels = archive["cluster_assignments"].reshape(-1).astype(np.int64)
    gpu = torch.from_numpy(x).cuda()
    k = 30
    packed = PackedCandidates.prepare(gpu)
    lab = torch.from_numpy(archived_labels).cuda()
    exact_centers, _ = packed.centers(lab, k)
    rng = np.random.default_rng(73)
    for _ in range(5):
        permutation = torch.from_numpy(rng.permutation(x.shape[0])).cuda()
        perm_centers, _ = PackedCandidates.prepare(gpu[permutation]).centers(
            lab[permutation], k
        )
        if not torch.equal(exact_centers, perm_centers):
            raise ArithmeticError("Exact centroid reduction depends on row order")
    print("HISTORICAL_CENTROIDS_ORDER_INDEPENDENT", flush=True)

    # Reuse identical initial center tensors across all three backends.
    initializations = [
        np.ascontiguousarray(
            kmeans_plusplus(x, n_clusters=k, random_state=42 + i)[0], dtype=np.float32
        )
        for i in range(args.starts)
    ]
    gpu_initializations = [
        torch.from_numpy(centers).cuda() for centers in initializations
    ]
    # First-call compilation and initialization stay outside measured warm fits.
    old.KMeansSingularity(k, max_iter=300, tol=1e-4).fit(gpu, gpu_initializations[0])
    exact_kmeans(gpu, gpu_initializations[0])
    KMeans(
        n_clusters=k,
        init=initializations[0],
        n_init=1,
        random_state=42,
        algorithm="lloyd",
    ).fit(x)
    torch.cuda.synchronize()

    records = []
    for i, (init, gpu_init) in enumerate(zip(initializations, gpu_initializations)):
        start = perf_counter()
        sk = KMeans(
            n_clusters=k,
            init=init,
            n_init=1,
            max_iter=300,
            tol=1e-4,
            random_state=42 + i,
            algorithm="lloyd",
        ).fit(x)
        sk_seconds = perf_counter() - start
        sk_labels = sk.labels_.astype(np.int64)
        start = perf_counter()
        legacy = old.KMeansSingularity(k, max_iter=300, tol=1e-4).fit(gpu, gpu_init)
        if legacy.cluster_centers_ is None:
            raise ArithmeticError("Mantra produced no centers")
        legacy_labels, _ = old.kmeans_assign_triton(gpu, legacy.cluster_centers_)
        torch.cuda.synchronize()
        legacy_seconds = perf_counter() - start
        old_labels = legacy_labels.cpu().numpy().astype(np.int64)
        start = perf_counter()
        result = exact_kmeans(gpu, gpu_init)
        torch.cuda.synchronize()
        exact_seconds = perf_counter() - start
        start = perf_counter()
        inertia_units = certify_kmeans(gpu, result)
        cert_seconds = perf_counter() - start
        exact_labels = result.labels.cpu().numpy().astype(np.int64)
        record = {
            "start": i,
            "initial_sha256": hashlib.sha256(init.tobytes()).hexdigest(),
            "sklearn_seconds": sk_seconds,
            "mantra_seconds": legacy_seconds,
            "exact_gpu_seconds": exact_seconds,
            "lean_seconds": cert_seconds,
            "exact_certified_seconds": exact_seconds + cert_seconds,
            "sklearn_iterations": sk.n_iter_,
            "mantra_iterations": legacy.n_iter_,
            "exact_iterations": result.iterations,
            "sklearn_inertia": objective(x, sk.cluster_centers_, sk_labels),
            "mantra_inertia": objective(
                x, legacy.cluster_centers_.cpu().numpy(), old_labels
            ),
            "exact_inertia": objective(x, result.centers.cpu().numpy(), exact_labels),
            "exact_inertia_squared_units": str(inertia_units),
            "ari_exact_sklearn": float(adjusted_rand_score(exact_labels, sk_labels)),
            "ari_exact_mantra": float(adjusted_rand_score(exact_labels, old_labels)),
        }
        records.append(record)
        print(json.dumps(record), flush=True)

    times = (
        "sklearn_seconds",
        "mantra_seconds",
        "exact_gpu_seconds",
        "lean_seconds",
        "exact_certified_seconds",
    )
    # Time fields mixed with other scalar types in the saved record.
    medians = {key: median(float(record[key]) for record in records) for key in times}
    if git("rev-parse", "HEAD") != rev or git(
        "status", "--porcelain", "--untracked-files=no"
    ):
        raise RuntimeError("Source changed during benchmark")
    report = {
        "source_revision": rev,
        "remote_ref": args.remote_ref,
        "historical_bank_sha256": bank_hash,
        "bank_shape": list(x.shape),
        "mantra_source_sha256": LEGACY_SHA,
        "gpu": torch.cuda.get_device_name(),
        "torch": torch.__version__,
        "kernel_replay": "passed",
        "rounding_boundary_checks": "passed",
        "historical_order_independence": "passed",
        "starts": records,
        "median_seconds": medians,
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["median_seconds"], indent=2), flush=True)


if __name__ == "__main__":
    main()
