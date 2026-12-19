"""Ablate cell representations while holding the Dixit comparison fixed."""

import csv
import json
import random
import warnings
from collections.abc import Mapping, Sequence
from io import BytesIO
from typing import Any

import igraph as ig
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from numpy.typing import NDArray
from sklearn.cluster import KMeans
from sklearn.decomposition import NMF, PCA, non_negative_factorization
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import adjusted_rand_score
from sklearn.neighbors import NearestNeighbors
from threadpoolctl import threadpool_limits
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.dixit_gene_states import (
    SEED,
    _correlation,
    _merge,
    _moments,
    _read_counts,
    _welch,
    _z_expression,
)

PC_RANKS = (5, 10, 20, 30, 50)
NEIGHBORS = 200
NMF_RANK = 10
NMF_RESTARTS = 12
NMF_COVERAGE_MIN = 9
NMF_MAX_ITER = 1500


# Cell IDs, gene IDs, symbols, counts, totals, BAMI weights, program IDs,
# shared gene indices, baseline labels, z-scores, PCA input, panel indices.
# Artifact arrays span string, integer and floating dtypes; NumPy dtype
# polymorphism is intentional here. Individual operations verify their axes.
type Array = NDArray[Any]

type ComparisonInputs = tuple[
    Array,
    Array,
    Array,
    Array,
    Array,
    Array,
    Array,
    Array,
    Array,
    Array,
    Array,
    Array,
]
type Audit = dict[str, object]
type SavedArrays = dict[str, Array]
type SummaryRow = tuple[
    str, int, int, int, float, int, float | str, float | str, float | str, int | str
]
type SimilarityRow = tuple[str, int, int, int, int, float, float]


def _fixed_infomap(embedding: Array, neighbors: int = NEIGHBORS) -> Array:
    """Construct the undirected union of each cell's k nearest neighbors."""
    n = len(embedding)
    if neighbors < 1 or neighbors >= n:
        raise ValueError("Neighbor count must lie in [1, n_cells)")
    nbrs = NearestNeighbors(n_neighbors=neighbors + 1).fit(embedding)
    indices = nbrs.kneighbors(embedding, return_distance=False)
    # Truncate after dropping self: ties can place self outside the returned
    # k+1 candidates, in which case retaining every candidate gives k+1 edges.
    cols = np.concatenate([row[row != i][:neighbors] for i, row in enumerate(indices)])
    rows = np.repeat(np.arange(n, dtype=np.int64), neighbors)
    lo, hi = np.minimum(rows, cols), np.maximum(rows, cols)
    encoded = np.unique(lo * n + hi)
    edges = np.stack((encoded // n, encoded % n), axis=1)
    graph = ig.Graph(n=n, edges=edges.tolist(), directed=False)
    ig.set_random_number_generator(random.Random(SEED))
    return np.asarray(graph.community_infomap(trials=10).membership)


def _fit_cnmf(
    counts: Array, totals: Array, top: Array
) -> tuple[Array, Audit, SavedArrays]:
    """Fit 12 independent 10-component NMFs and form robust consensus programs."""
    # Shared lowess-ranked gene panel and full-library normalization. Match the
    # PCA standard-deviation floor without centering (NMF requires nonnegativity).
    x = counts[top] * (10_000.0 / totals).astype(np.float32)[None, :]
    np.log2(x + 1, out=x)
    x /= np.maximum(x.std(axis=1, dtype=np.float64), 0.1).astype(np.float32)[:, None]
    x = np.ascontiguousarray(x.T)
    candidates = []
    fits = []
    for restart in range(NMF_RESTARTS):
        model = NMF(
            n_components=NMF_RANK,
            init="random",
            solver="cd",
            max_iter=NMF_MAX_ITER,
            tol=1e-4,
            random_state=SEED + restart,
        )
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ConvergenceWarning)
            model.fit_transform(x)
        h = model.components_
        norms = np.linalg.norm(h, axis=1, keepdims=True)
        if np.any(norms <= 0) or np.any(~np.isfinite(h)):
            raise ValueError("Invalid NMF component")
        candidates.append(h / norms)
        fits.append(
            {
                "restart": restart,
                "iterations": model.n_iter_,
                "reconstruction_error": float(model.reconstruction_err_),
                "convergence_warning": any(
                    issubclass(w.category, ConvergenceWarning) for w in caught
                ),
            }
        )
        print("NMF restart", restart + 1, "/", NMF_RESTARTS, fits[-1], flush=True)
    bank = np.concatenate(candidates)
    km = KMeans(
        n_clusters=NMF_RANK,
        init="k-means++",
        n_init=10,
        random_state=SEED,
        algorithm="lloyd",
        max_iter=300,
        tol=1e-4,
    )
    membership = km.fit_predict(bank)
    restart_ids = np.repeat(np.arange(NMF_RESTARTS), NMF_RANK)
    coverage = [len(np.unique(restart_ids[membership == j])) for j in range(NMF_RANK)]
    retained = [j for j, c in enumerate(coverage) if c >= NMF_COVERAGE_MIN]
    if len(retained) < 2:
        raise ValueError(f"Fewer than two stable consensus components: {coverage}")
    consensus = np.stack([np.median(bank[membership == j], axis=0) for j in retained])
    consensus /= np.linalg.norm(consensus, axis=1, keepdims=True)
    h = np.ascontiguousarray(consensus, dtype=np.float32)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ConvergenceWarning)
        usage, _, iters = non_negative_factorization(
            x,
            H=h,
            n_components=len(retained),
            init="custom",
            update_H=False,
            solver="cd",
            max_iter=NMF_MAX_ITER,
            tol=1e-4,
            random_state=SEED,
        )
    total = usage.sum(axis=1, keepdims=True)
    if np.any(total <= 0):
        # A completely zero projected cell has no identifiable usage. Preserve
        # its position with zero weights instead of introducing pseudocounts.
        total = np.where(total > 0, total, 1)
    embedding = usage / total
    audit: Audit = {
        "rank": NMF_RANK,
        "restarts": fits,
        "coverage": coverage,
        "retained_clusters": retained,
        "refit_iterations": iters,
        "refit_convergence_warning": any(
            issubclass(w.category, ConvergenceWarning) for w in caught
        ),
        "zero_usage_cells": int(np.count_nonzero(usage.sum(axis=1) <= 0)),
    }
    arrays: SavedArrays = {
        "cnmf_candidate_bank": bank,
        "cnmf_candidate_cluster": np.asarray(membership),
        "cnmf_consensus": consensus,
        "cnmf_usage": np.asarray(usage),
        "cnmf_retained_cluster_ids": np.asarray(retained),
    }
    return np.asarray(embedding), audit, arrays


def _read_inputs(context: StageContext[BuildConfig]) -> ComparisonInputs:
    with context.input_file("wild_type_counts").open() as stream:
        cells, genes, symbols, counts, totals = _read_counts(stream)
    with (
        context.input_file("fit").open() as stream,
        np.load(stream, allow_pickle=False) as fit,
    ):
        weights = fit["programs"]
        panel = fit["gene_ids"]
        programs = fit["retained_cluster_ids"]
    with (
        context.input_file("state_reference").open() as stream,
        np.load(stream, allow_pickle=False) as ref,
    ):
        if not np.array_equal(cells, ref["cell_barcodes"]):
            raise ValueError("Baseline cell axis differs")
        baseline_labels = ref["labels"]
        variable_genes = ref["pca_gene_ids"]
    lookup = {str(g): i for i, g in enumerate(genes)}
    pairs = [
        (i, lookup[str(g).split(".")[0]])
        for i, g in enumerate(panel)
        if str(g).split(".")[0] in lookup
    ]
    a, b = np.asarray(pairs).T
    if weights.shape != (25, 2000) or len(a) != 1841:
        raise ValueError("Fixed comparison input differs from baseline")
    z, pca_z, top = _z_expression(counts, totals)
    if not np.array_equal(genes[top], variable_genes):
        raise ValueError("Variable-gene selection differs from baseline")
    return (
        cells,
        genes,
        symbols,
        counts,
        totals,
        weights[:, a],
        programs,
        b,
        baseline_labels,
        z,
        pca_z,
        top,
    )


def _write_report(
    context: StageContext[BuildConfig],
    arms: Sequence[tuple[str, Array]],
    data: ComparisonInputs,
    audit: Audit,
    extra: Mapping[str, Array],
    *,
    neighbor_counts: Mapping[str, int] | None = None,
) -> None:
    cells, genes, symbols, _, _, weights, programs, shared, baseline, z, _, top = data
    labels_out: list[Array] = []
    initials_out: list[Array] = []
    effects_out: list[Array] = []
    t_out: list[Array] = []
    arm_out: list[str] = []
    state_out: list[int] = []
    summary: list[SummaryRow] = []
    rows: list[SimilarityRow] = []
    best_rows: list[Array] = []
    arm_audit: dict[str, object] = {}
    audit["arms"] = arm_audit

    for arm, embedding in arms:
        print("Clustering arm", arm, embedding.shape, flush=True)
        neighbors = NEIGHBORS if neighbor_counts is None else neighbor_counts[arm]
        initial = _fixed_infomap(embedding, neighbors)
        labels, merges = _merge(z, embedding, initial)
        states = np.unique(labels)
        ari = float(adjusted_rand_score(baseline, labels))
        labels_out.append(labels)
        initials_out.append(initial)
        arm_audit[arm] = {
            "dimensions": int(embedding.shape[1]),
            "neighbor_count": neighbors,
            "initial_states": len(np.unique(initial)),
            "state_sizes": np.bincount(labels).tolist(),
            "merge_history": merges,
            "ari_to_baseline": ari,
        }
        if len(states) < 2:
            summary.append(
                (
                    arm,
                    embedding.shape[1],
                    len(np.unique(initial)),
                    len(states),
                    ari,
                    len(shared),
                    "",
                    "",
                    "",
                    "",
                )
            )
            best_rows.append(np.full(len(programs), np.nan))
            continue
        effects: list[Array] = []
        ts: list[Array] = []
        for s in states:
            a = _moments(z, np.flatnonzero(labels == s))
            b = _moments(z, np.flatnonzero(labels != s))
            t, _ = _welch(a, b)
            effects.append(a[1] - b[1])
            ts.append(t)
        effect = np.stack(effects)
        t = np.stack(ts)
        effects_out.append(effect)
        t_out.append(t)
        arm_out.extend([arm] * len(states))
        state_out.extend(int(state) for state in states)
        rho = _correlation(weights, effect[:, shared])
        rho_t = _correlation(weights, t[:, shared])
        if np.any(~np.isfinite(rho)) or np.any(~np.isfinite(rho_t)):
            raise ValueError(f"Undefined comparison in {arm}")
        best = rho.max(axis=1)
        best_rows.append(best)
        summary.append(
            (
                arm,
                embedding.shape[1],
                len(np.unique(initial)),
                len(states),
                ari,
                len(shared),
                float(rho.max()),
                float(np.median(best)),
                float(best.mean()),
                int(np.sum(best > 0.2)),
            )
        )
        for i, p in enumerate(programs):
            for j, s in enumerate(states):
                rows.append(
                    (
                        arm,
                        int(p),
                        int(s),
                        int(np.sum(labels == s)),
                        len(shared),
                        float(rho[i, j]),
                        float(rho_t[i, j]),
                    )
                )
        print("Arm result:", summary[-1], flush=True)

    with context.outputs["ablation_summary"].open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        w = csv.writer(stream)
        w.writerow(
            (
                "arm",
                "dimensions",
                "initial_states",
                "final_states",
                "ari_to_10pc_unweighted",
                "shared_genes",
                "max_rho",
                "median_best_rho",
                "mean_best_rho",
                "programs_best_rho_gt_0_2",
            )
        )
        w.writerows(summary)
    with context.outputs["ablation_similarity"].open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        w = csv.writer(stream)
        w.writerow(
            (
                "arm",
                "program_id",
                "state",
                "state_size",
                "shared_genes",
                "spearman_mean_z_difference",
                "spearman_welch_t",
            )
        )
        w.writerows(rows)
    if "allow_pickle" in extra:
        raise ValueError("Reserved NPZ field allow_pickle")
    with context.outputs["ablation_states"].open("wb") as stream:
        np.savez_compressed(
            stream,
            cell_barcodes=cells,
            gene_ids=genes,
            symbols=symbols,
            variable_genes=genes[top],
            arm_names=np.asarray([arm for arm, _ in arms]),
            labels=np.stack(labels_out),
            initial_labels=np.stack(initials_out),
            state_arm=np.asarray(arm_out),
            state_id=np.asarray(state_out),
            mean_z_difference=np.concatenate(effects_out)
            if effects_out
            else np.zeros((0, len(genes))),
            welch_t=np.concatenate(t_out) if t_out else np.zeros((0, len(genes))),
            allow_pickle=False,
            **extra,
        )
    with context.outputs["ablation_audit"].open("w", encoding="utf-8") as stream:
        json.dump(audit, stream, indent=2)
    mat = np.asarray(best_rows).T
    fig = Figure(figsize=(max(6, len(arms) * 1.2), 12.5), dpi=160, layout="constrained")
    FigureCanvasAgg(fig)
    ax = fig.subplots()
    vmax = max(0.5, float(np.nanmax(mat))) if np.isfinite(mat).any() else 0.5
    im = ax.imshow(mat, cmap="RdBu_r", vmin=-vmax, vmax=vmax, aspect="auto")
    ax.set_xticks(range(len(arms)), [a for a, _ in arms], rotation=45, ha="right")
    ax.set_yticks(range(len(programs)), [str(p) for p in programs])
    ax.set_ylabel("Fixed BAMI program ID")
    ax.set_title("Best gene-level state correlation by representation")
    for i in range(len(programs)):
        for j in range(len(arms)):
            if np.isfinite(mat[i, j]):
                ax.text(
                    j,
                    i,
                    f"{mat[i, j]:.2f}",
                    ha="center",
                    va="center",
                    fontsize=8,
                    color="white" if abs(mat[i, j]) > vmax * 0.65 else "#18212a",
                )
    fig.colorbar(im, ax=ax, shrink=0.65).set_label(
        "Maximum Spearman ρ across reconstructed states"
    )
    image = BytesIO()
    fig.savefig(image, format="png", facecolor="white")
    with context.outputs["ablation_heatmap"].open("wb") as stream:
        stream.write(image.getvalue())


@build(config=BuildConfig)
def ablate_dixit_pca(context: StageContext[BuildConfig]) -> None:
    """Evaluate 5, 10, 20, 30 and 50 PCs, with and without variance weighting."""
    with threadpool_limits(limits=4):
        data = _read_inputs(context)
        pca = PCA(n_components=50, svd_solver="randomized", random_state=SEED)
        scores = np.asarray(pca.fit_transform(data[-2]))
        arms: list[tuple[str, Array]] = []
        for n in PC_RANKS:
            arms.append(
                (
                    f"pca{n}_unweighted",
                    scores[:, :n] / np.asarray(pca.singular_values_)[:n],
                )
            )
            arms.append((f"pca{n}_weighted", scores[:, :n]))
        audit: Audit = {
            "neighbor_count": NEIGHBORS,
            "infomap_trials": 10,
            "seed": SEED,
            "pca_variance": pca.explained_variance_ratio_.tolist(),
        }
        _write_report(
            context,
            arms,
            data,
            audit,
            {
                "pca_scores": scores,
                "pca_singular_values": np.asarray(pca.singular_values_),
            },
        )


@build(config=BuildConfig)
def ablate_dixit_cnmf(context: StageContext[BuildConfig]) -> None:
    """Independently fit consensus NMF before constructing the same fixed graph."""
    with threadpool_limits(limits=4):
        data = _read_inputs(context)
        embedding, nmf_audit, arrays = _fit_cnmf(data[3], data[4], data[-1])
        audit: Audit = {
            "neighbor_count": NEIGHBORS,
            "infomap_trials": 10,
            "seed": SEED,
            "cnmf": nmf_audit,
        }
        _write_report(context, [("cnmf_usage", embedding)], data, audit, arrays)
