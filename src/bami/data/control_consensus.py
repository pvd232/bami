"""Cluster training candidates and retain programs supported across restarts."""

import json
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import numpy as np
import torch
from numpy.typing import NDArray
from sklearn.cluster import kmeans_plusplus
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.control_candidates import signed_feature_axis
from bami.diagnostics.candidate_density import (
    CandidateDensity,
    density_scores,
    retain_density,
)
from bami.diagnostics.exact_kmeans import certify_kmeans_batch, exact_kmeans

THRESHOLD = Fraction("0.7214")
VERIFIERS = Path(__file__).resolve().parents[3] / "lean/.lake/build/bin"


@dataclass(frozen=True)
class Clustering:
    """The winning exact clustering plus the full initialization inventory."""

    labels: NDArray[np.int32]
    centers: NDArray[np.float32]
    counts: NDArray[np.int64]
    start_labels: NDArray[np.int32]
    start_centers: NDArray[np.float32]
    starts: NDArray[np.int32]
    inertias: tuple[int, ...]
    iterations: tuple[int, ...]


def cluster(
    programs: NDArray[np.float32],
    density: tuple[CandidateDensity, ...],
    seed: int,
) -> Clustering:
    """Fit ten checked Lloyd initializations to one density-surviving inventory."""
    selected = np.asarray(
        [
            i
            for i, row in enumerate(density)
            if retain_density(row.density, THRESHOLD)
        ],
        dtype=np.int32,
    )
    return cluster_selected(programs, selected, seed)


def cluster_selected(
    programs: NDArray[np.float32], selected: NDArray[np.int32], seed: int
) -> Clustering:
    """Keep original occurrence IDs across filtering, restarts and all ten starts."""
    r, k, p = programs.shape
    if selected.ndim != 1 or (selected < 0).any() or (selected >= r*k).any() or (np.diff(selected) <= 0).any():
        raise ValueError("Expected ordered unique candidate IDs")
    if len(selected) < k:
        raise ValueError("Fewer candidates than clusters")
    candidates = np.ascontiguousarray(programs.reshape(r * k, p)[selected])
    device = torch.from_numpy(candidates).to("cuda")
    rng = np.random.RandomState(seed)
    starts: list[NDArray[np.int32]] = []
    labels: list[NDArray[np.int32]] = []
    centers: list[NDArray[np.float32]] = []
    results = []
    iterations: list[int] = []
    for _ in range(10):
        initial, positions = kmeans_plusplus(candidates, n_clusters=k, random_state=rng)
        result = exact_kmeans(
            device, torch.from_numpy(initial).to("cuda"), max_iterations=300
        )
        results.append(result)
        starts.append(selected[positions])
        labels.append(result.labels.cpu().numpy().astype(np.int32))
        centers.append(result.centers.cpu().numpy())
        iterations.append(result.iterations)
    inertias = certify_kmeans_batch(device, results, verifier=VERIFIERS / "exactKMeans")
    best = min(range(10), key=inertias.__getitem__)
    assignments = np.full(r * k, -1, dtype=np.int32)
    assignments[selected] = labels[best]
    assignments = assignments.reshape(r, k)
    counts = (assignments[:, :, None] == np.arange(k)).any(axis=1).sum(axis=0)
    if np.any(counts <= 0):
        raise ValueError("Empty consensus cluster")
    return Clustering(
        assignments,
        centers[best],
        counts,
        np.stack(labels),
        np.stack(centers),
        np.stack(starts),
        inertias,
        tuple(iterations),
    )


@build(config=BuildConfig)
def fit_consensus(context: StageContext[BuildConfig]) -> None:
    """Publish the primary consensus and its retained program rows.

    VIPER supplies the candidate output of this variant. A cluster counts
    at most once per restart, even if several of its candidates came from
    that restart. Nine of twelve is the smallest integer meeting 70%.
    """
    raw = context.input_file("candidates").read_bytes()
    with np.load(BytesIO(raw), allow_pickle=False) as archive:
        programs = archive["programs"]
        genes = archive["gene_ids"]
        seed = int(archive["seed"].item())
        treatment = str(archive["treatment"].item())
        signed = treatment != "poisson_clip"
        features = archive["feature_ids"] if signed else genes
    expected_features = signed_feature_axis(genes) if signed else genes
    if (
        programs.shape != (12, 30, len(expected_features))
        or not np.array_equal(features, expected_features)
        or programs.dtype.str != "<f4"
        or not np.isfinite(programs).all()
        or np.any(programs < 0)
        or len(genes) != 2000
        or len({str(g).split(".")[0] for g in genes}) != 2000
    ):
        raise ValueError("Invalid candidate inventory")
    density = density_scores(
        programs, 3, device="cuda", verifier=VERIFIERS / "candidateDensity"
    )
    payload: dict[str, object] = {
        "candidate_sha256": np.asarray(sha256(raw).hexdigest()),
        "treatment": np.asarray(treatment),
        "gene_ids": genes,
        "seed": np.asarray(seed),
        "density_bounds": np.asarray(
            [[str(row.density.lower), str(row.density.upper)] for row in density]
        ),
        "neighbors": json.dumps(
            [
                [
                    [neighbor.index, str(neighbor.squared_units)]
                    for neighbor in row.neighbors
                ]
                for row in density
            ],
            separators=(",", ":"),
        ),
        "density_checker_sha256": sha256(
            (VERIFIERS / "candidateDensity").read_bytes()
        ).hexdigest(),
        "kmeans_checker_sha256": sha256(
            (VERIFIERS / "exactKMeans").read_bytes()
        ).hexdigest(),
    }
    if signed:
        payload["feature_ids"] = features
    fit = cluster(programs, density, seed)
    retained = np.flatnonzero(fit.counts >= 9).astype(np.int32)
    if not len(retained):
        raise ValueError("No cluster reached nine distinct restarts")
    with context.outputs["consensus"].open("wb") as stream:
        np.savez(
            stream,
            **payload,
            primary_labels=fit.labels,
            primary_centers=fit.centers,
            primary_counts=fit.counts,
            primary_start_labels=fit.start_labels,
            primary_start_centers=fit.start_centers,
            primary_starts=fit.starts,
            primary_inertias=np.asarray([str(i) for i in fit.inertias]),
            primary_iterations=np.asarray(fit.iterations),
            retained_cluster_ids=retained,
            programs=fit.centers[retained],
        )
