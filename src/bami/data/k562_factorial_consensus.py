"""Recover consensus centers from the frozen remove-intercept/clip bank."""

from hashlib import sha256
from io import BytesIO

import numpy as np
from sklearn.cluster import KMeans
from threadpoolctl import threadpool_limits
from viper.config import BuildConfig
from viper.stages import StageContext, build

CANDIDATE_SHA256 = "ad810a0fc4ecdd2e1d8ce8efa1d4bf708662fb2b18bcd9b2714b56f15e6d9ef0"


@build(config=BuildConfig)
def recover_clipped_consensus(context: StageContext[BuildConfig]) -> None:
    """Replay only consensus clustering; preserve all saved candidate weights."""
    with context.input_file("candidates").open() as stream:
        raw = stream.read()
    if sha256(raw).hexdigest() != CANDIDATE_SHA256:
        raise ValueError("Candidate bank differs from the recorded factorial artifact")

    with np.load(BytesIO(raw), allow_pickle=False) as archive:
        normalized = archive["programs"]
        saved_assignments = archive["assignments"]
        gene_ids = archive["gene_ids"]
        seed = int(archive["seed"].item())

    if normalized.shape != (12, 30, 2000) or saved_assignments.shape != (12, 30):
        raise ValueError("Unexpected saved candidate bank dimensions")
    if gene_ids.shape != (2000,) or len(set(gene_ids)) != 2000:
        raise ValueError("Invalid gene axis")

    # Recreate the historical sklearn centers with the frozen configuration.
    with threadpool_limits(limits=1):
        clustering = KMeans(
            n_clusters=30,
            init="k-means++",
            n_init=10,
            max_iter=300,
            tol=1e-4,
            algorithm="lloyd",
            random_state=seed,
        ).fit(normalized.reshape(360, 2000))

    assignments = clustering.labels_.reshape(12, 30)
    if not np.array_equal(assignments, saved_assignments):
        raise ValueError("Replay differs from archived cluster membership")

    # One vote per restart; 70% of 12 requires at least nine restarts.
    votes = np.array(
        [sum(cluster in row for row in assignments) for cluster in range(30)],
        dtype=np.int32,
    )
    retained = np.flatnonzero(10 * votes >= 7 * 12).astype(np.int32)
    programs = np.clip(clustering.cluster_centers_[retained], 0, None)

    with context.outputs["consensus_programs"].open("wb") as stream:
        np.savez(
            stream,
            programs=programs,
            gene_ids=gene_ids,
            retained_cluster_ids=retained,
            restart_coverage=votes.astype(np.float32) / 12,
            cluster_assignments=assignments,
            normalized_restart_programs=normalized,
        )
