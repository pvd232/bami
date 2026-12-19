"""Fit exact consensus clusterings for frozen candidate-density conditions."""

import json
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import Literal

import numpy as np
import torch
from numpy.typing import NDArray
from sklearn.cluster import kmeans_plusplus
from viper.config import BuildConfig, DiagnosticConfig
from viper.metrics import metric
from viper.stages import StageContext, build, diagnostic

from bami.diagnostics.candidate_density import retain_density
from bami.diagnostics.cnmf_density import CANDIDATE_SHA256
from bami.diagnostics.control_preprocessing import (
    mean_cluster_coverage,
    retained_cluster_count,
)
from bami.diagnostics.exact_kmeans import (
    certify_kmeans,
    exact_kmeans,
)
from bami.diagnostics.restart_similarity import Interval
from bami.proofs import PopulationRate

type FilterCondition = Literal["unfiltered", "primary", "aggressive", "conservative"]

CONDITIONS: tuple[FilterCondition, ...] = (
    "unfiltered",
    "primary",
    "aggressive",
    "conservative",
)
CALIBRATION_RUN = "01MA7B6EHS8MPCW4ZTJ12713YF"
CALIBRATION_SHA256 = "6d8ad6defcd31b4013b140510e6436d2ce09d408928beb010dc7d550ecb1d46d"


class FilterConsensusConfig(BuildConfig):
    """Select one frozen density condition and consensus fit budget."""

    condition: FilterCondition
    initializations: int = 10
    max_iterations: int = 300


@metric(specification=PopulationRate.rate)
def candidate_retention(kept: Fraction, total: Fraction) -> Fraction:
    """Return the fraction of original candidate occurrences retained: kept / total."""
    return kept / total


@build(config=FilterConsensusConfig)
def fit_filter_consensus(context: StageContext[FilterConsensusConfig]) -> None:
    """Recluster the declared bank with optional density filtering and exact replay."""

    with context.input_file("candidates").open() as stream:
        raw = stream.read()
    if sha256(raw).hexdigest() != CANDIDATE_SHA256:
        raise ValueError("Candidate bank digest mismatch")
    with np.load(BytesIO(raw), allow_pickle=False) as archive:
        programs = archive["programs"]
        genes = archive["gene_ids"]
        seed = int(archive["seed"].item())

    with context.input_file("calibration").open() as stream:
        raw = stream.read()
    if sha256(raw).hexdigest() != CALIBRATION_SHA256:
        raise ValueError("Density calibration digest mismatch")
    calibration = json.loads(raw)
    with context.input_file("thresholds").open() as stream:
        manifest = json.load(stream)
    if (
        manifest["calibration_run"] != CALIBRATION_RUN
        or manifest["calibration_sha256"] != CALIBRATION_SHA256
        or manifest["candidate_sha256"] != CANDIDATE_SHA256
        or calibration["candidate_sha256"] != CANDIDATE_SHA256
    ):
        raise ValueError("Frozen filter inputs disagree")

    R, K, p = programs.shape
    N = R * K
    if (R, K, p) != (12, 30, 2000) or programs.dtype.str != "<f4":
        raise ValueError("Unexpected candidate tensor")
    if genes.shape != (p,) or len(np.unique(genes)) != p:
        raise ValueError("Invalid ordered gene axis")
    rows = calibration["candidates"]
    if [row["candidate"] for row in rows] != list(range(N)):
        raise ValueError("Incomplete ordered density inventory")

    condition = context.config.condition
    thresholds = {
        row["name"]: Fraction(row["threshold"]) for row in manifest["thresholds"]
    }
    if set(thresholds) != {"primary", "aggressive", "conservative"}:
        raise ValueError("Unexpected threshold manifest")
    threshold = None if condition == "unfiltered" else thresholds[condition]
    keep: list[int] = []
    for i, row in enumerate(rows):
        lo, hi = Fraction(row["lower"]), Fraction(row["upper"])
        if not 0 <= lo <= hi or row["restart"] != i // K or row["component"] != i % K:
            raise ValueError("Invalid candidate density enclosure or occurrence")
        if threshold is None or retain_density(Interval(lo, hi), threshold):
            keep.append(i)

    indices = np.asarray(keep, dtype=np.int32)
    expected = (
        N
        if threshold is None
        else next(
            item["retained"]
            for item in manifest["thresholds"]
            if item["name"] == condition
        )
    )
    if len(indices) != expected or len(indices) < K:
        raise ValueError("Unexpected density survivor inventory")

    candidates = np.ascontiguousarray(programs.reshape(N, p)[indices])
    gpu = torch.from_numpy(candidates).to("cuda")
    rng = np.random.RandomState(seed)
    verifier = (
        Path(__file__).resolve().parents[3]
        / "lean"
        / ".lake"
        / "build"
        / "bin"
        / "exactKMeans"
    )
    verifier_hash = sha256()
    with verifier.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            verifier_hash.update(chunk)

    if context.config.initializations != 10 or context.config.max_iterations != 300:
        raise ValueError("Unexpected frozen consensus fit budget")

    print(
        f"{condition}: {len(indices)}/{N} candidates; {K} clusters, "
        f"{context.config.initializations} initializations on CUDA.",
        flush=True,
    )
    starts: list[NDArray[np.int32]] = []
    all_labels: list[NDArray[np.int32]] = []
    all_centers: list[NDArray[np.float32]] = []
    inertias: list[int] = []
    iterations: list[int] = []
    for i in range(context.config.initializations):
        initial, initial_positions = kmeans_plusplus(
            candidates,
            n_clusters=K,
            random_state=rng,
        )
        result = exact_kmeans(
            gpu,
            torch.from_numpy(initial).to("cuda"),
            max_iterations=context.config.max_iterations,
        )
        inertia = certify_kmeans(gpu, result, verifier=verifier)
        starts.append(indices[initial_positions])
        labels = result.labels.cpu().numpy().astype(np.int32)
        centers = result.centers.cpu().numpy()
        all_labels.append(labels)
        all_centers.append(centers)
        inertias.append(inertia)
        iterations.append(result.iterations)
        print(
            f"{condition}: initialization {i + 1}/10; "
            f"{result.iterations} iterations; Lean verified.",
            flush=True,
        )

    best = min(range(len(inertias)), key=inertias.__getitem__)
    labels = np.full(N, -1, dtype=np.int32)
    labels[indices] = all_labels[best]
    counts = (labels.reshape(R, K, 1) == np.arange(K)).any(axis=1).sum(axis=0)
    if np.any(counts == 0):
        raise ValueError("Selected fit includes empty cluster")
    with context.outputs["clustering"].open("wb") as stream:
        np.savez(
            stream,
            candidate_sha256=CANDIDATE_SHA256,
            calibration_sha256=CALIBRATION_SHA256,
            verifier_sha256=verifier_hash.hexdigest(),
            condition=condition,
            threshold="" if threshold is None else str(threshold),
            seed=seed,
            gene_ids=genes,
            candidate_ids=indices,
            initial_candidate_ids=np.stack(starts),
            initialization_labels=np.stack(all_labels),
            initialization_centers=np.stack(all_centers),
            initialization_inertia=np.asarray([str(x) for x in inertias]),
            initialization_iterations=np.asarray(iterations),
            selected_start=best,
            labels=labels.reshape(R, K),
            centers=all_centers[best],
            restart_counts=counts,
        )
    print(
        f"{condition}: selected initialization {best + 1}; artifact saved.", flush=True
    )


@diagnostic(config=DiagnosticConfig)
def summarize_filter_memberships(context: StageContext[DiagnosticConfig]) -> None:
    """Record exact coverage rates from complete selected label inventories.

    This stage records cluster membership and count summaries; separation and
    split recovery require the downstream mask-aware independent replay.
    """
    report: dict[str, object] = {}
    for condition in CONDITIONS:
        with context.input_file(condition).open() as stream:
            with np.load(stream, allow_pickle=False) as archive:
                labels = archive["labels"]
                ids = archive["candidate_ids"]
                expected_counts = archive["restart_counts"]
                if (
                    str(archive["candidate_sha256"].item()) != CANDIDATE_SHA256
                    or str(archive["calibration_sha256"].item()) != CALIBRATION_SHA256
                    or str(archive["condition"].item()) != condition
                ):
                    raise ValueError("Unexpected clustering identity")
                if labels.shape != (12, 30):
                    raise ValueError("Unexpected selected label dimensions")
                if not np.array_equal(np.flatnonzero(labels.reshape(-1) >= 0), ids):
                    raise ValueError("Selected occurrence inventory mismatch")
                if np.any(labels < -1) or np.any(labels >= 30):
                    raise ValueError("Invalid selected labels")
                R, K = labels.shape
                counts = (labels[:, :, None] == np.arange(K)).any(axis=1).sum(axis=0)
                if not np.array_equal(counts, expected_counts):
                    raise ValueError("Restart vote inventory mismatch")

        kept = int(len(ids))
        total = R * K
        share = context.evaluate(
            candidate_retention,
            Fraction(kept),
            Fraction(total),
            require_certified=True,
        )
        coverage = context.evaluate(
            mean_cluster_coverage,
            Fraction(int(counts.sum())),
            Fraction(K),
            Fraction(R),
            require_certified=True,
        )
        coverage_ids = np.flatnonzero(10 * counts >= 7 * R)
        count = context.evaluate(
            retained_cluster_count,
            Fraction(K),
            Fraction(K - len(coverage_ids)),
            require_certified=True,
        )
        report[condition] = {
            "candidates": kept,
            "candidate_share": str(share.exact("value")),
            "all_cluster_restart_counts": counts.tolist(),
            "all_clusters_mean_coverage": str(coverage.exact("value")),
            "coverage_retained_ids": coverage_ids.tolist(),
            "coverage_retained_clusters": int(count.exact("value")),
        }
        print(
            f"{condition}: {kept} candidates; {len(coverage_ids)}/{K} clusters satisfy coverage.",
            flush=True,
        )
    context.outputs["membership_summary"].write_text(json.dumps(report, indent=2))
