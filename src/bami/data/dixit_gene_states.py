"""Dixit GSE90063 wild-type K562 state reconstruction and gene-level validation."""

import csv
import gzip
import json
import random
import re
from io import BytesIO

import igraph as ig
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from scipy.stats import false_discovery_control, rankdata, ttest_ind_from_stats
from sklearn.decomposition import PCA
from sklearn.neighbors import NearestNeighbors
from statsmodels.nonparametric.smoothers_lowess import lowess
from threadpoolctl import threadpool_limits
from viper.authoring import download
from viper.config import BuildConfig
from viper.http import HttpRequestSpec, HttpRetrievalPolicy
from viper.outputs import output
from viper.roles import DataRole
from viper.stages import StageContext, build

GEO_URL = (
    "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE90nnn/GSE90063/"
    "suppl/GSE90063_k562_umi_wt.txt.gz"
)
GEO_SHA256 = "51ddb6e753a435c060ae542e5a20d3e3afea61ff83289016934d851a70e36f19"
SEED = 9
K_VALUES = (50, 75, 100, 125, 150, 200)
N_CELLS = 5409
N_FEATURES = 35635

DIXIT_WT_DOWNLOAD = download(
    stage_id="download_dixit_wt_k562",
    inputs={
        "wild_type_counts": HttpRequestSpec(
            url=GEO_URL,
            version="NCBI:GSE90063:k562_umi_wt",
            headers={"user-agent": "BAMI/0.1 (research reference download)"},
            expected_body_bytes=8_813_896,
            expected_body_sha256=GEO_SHA256,
        )
    },
    outputs={
        "wild_type_counts": output(
            relative_path="GSE90063_k562_umi_wt.txt.gz", data_role=DataRole.BENCHMARK
        )
    },
    http="httpx",
    policy=HttpRetrievalPolicy(
        allowed_schemes=frozenset({"https"}),
        allowed_hosts=frozenset({"ftp.ncbi.nlm.nih.gov"}),
        allowed_ports=frozenset({443}),
        max_redirects=3,
        max_body_bytes=8_813_896,
        timeout_seconds=180,
        inactivity_timeout_seconds=60,
    ),
)


def _read_counts(stream):
    """Read all features, accumulating full library sizes before filtering."""
    genes, symbols, rows = [], [], []
    with gzip.GzipFile(fileobj=stream) as data:
        cells = data.readline().decode().rstrip("\r\n").split("\t")[1:]
        if len(cells) != N_CELLS or len(set(cells)) != len(cells):
            raise ValueError("Unexpected cell axis")
        totals = np.zeros(len(cells), dtype=np.int64)
        feature_count = 0
        for line in data:
            feature_count += 1
            identifier, counts = line.rstrip(b"\r\n").split(b"\t", 1)
            x = np.fromstring(counts, dtype=np.int64, sep="\t")
            if x.shape != totals.shape or np.any(x < 0):
                raise ValueError("Invalid count row")
            totals += x
            # Mirror authors' example filtering of expressed genes (total UMI > 20).
            match = re.fullmatch(
                r"hg19_(ENSG\d+)(?:\.\d+)?_hg19_(.*)", identifier.decode()
            )
            if match is None or x.sum() <= 20:
                continue
            genes.append(match[1])
            symbols.append(match[2])
            rows.append(x.astype(np.float32))
    if feature_count != N_FEATURES or np.any(totals <= 0):
        raise ValueError("Unexpected feature axis or empty cell library")
    if len(set(genes)) != len(genes):
        raise ValueError("Duplicate expressed Ensembl gene IDs")
    return (
        np.asarray(cells),
        np.asarray(genes),
        np.asarray(symbols),
        np.stack(rows),
        totals,
    )


def _z_expression(counts, totals):
    raw_mean = counts.mean(axis=1, dtype=np.float64)
    y = counts * (10_000.0 / totals).astype(np.float32)[None, :]
    np.log2(y + 1, out=y)
    mean = y.mean(axis=1, dtype=np.float64)
    std = y.std(axis=1, dtype=np.float64)
    # The authors' released DC notebook uses log2 raw mean and normalized log SD.
    x = np.log2(raw_mean + 1)
    eligible = np.flatnonzero(x > 0.5)
    pred = lowess(std[eligible], x[eligible], frac=0.25, return_sorted=False)
    residual = std[eligible] - pred
    if len(eligible) < 1000:
        raise ValueError("Too few variable-gene candidates")
    top = eligible[np.argsort(-residual, kind="stable")[:1000]]
    # Use standard gene z-scores for DE; the notebook floors PCA gene SD at 0.1.
    z = (y - mean.astype(np.float32)[:, None]) / np.maximum(std, 1e-8).astype(
        np.float32
    )[:, None]
    pca_z = (y[top] - mean[top, None]) / np.maximum(std[top], 0.1)[:, None]
    return z, pca_z.T, top


def _partition(pc):
    """Choose initial Infomap partition by proximity to nine from above."""
    neighbors = NearestNeighbors(n_neighbors=max(K_VALUES) + 1).fit(pc)
    indices = neighbors.kneighbors(pc, return_distance=False)
    candidates = []
    sizes = []
    for k in K_VALUES:
        edges = {
            tuple(sorted((i, int(j))))
            for i, row in enumerate(indices)
            for j in row[: k + 1]
            if i != j
        }
        graph = ig.Graph(n=len(pc), edges=sorted(edges), directed=False)
        ig.set_random_number_generator(random.Random(SEED))
        group = np.asarray(graph.community_infomap(trials=10).membership)
        n = len(np.unique(group))
        sizes.append([int(k), int(n)])
        candidates.append((n < 9, abs(n - 9), k, group))
    _, _, k, initial = min(candidates, key=lambda t: t[:3])
    return initial, k, sizes


def _moments(z, group):
    n = len(group)
    x = z[:, group]
    mean = x.mean(axis=1, dtype=np.float64)
    var = x.var(axis=1, ddof=1, dtype=np.float64) if n > 1 else np.zeros(len(z))
    return n, mean, var


def _welch(a, b):
    n, a_mean, a_var = a
    m, b_mean, b_var = b
    if min(n, m) < 2:
        return np.zeros_like(a_mean), np.ones_like(a_mean)
    with np.errstate(divide="ignore", invalid="ignore"):
        stat, p = ttest_ind_from_stats(
            a_mean, np.sqrt(a_var), n, b_mean, np.sqrt(b_var), m, equal_var=False
        )
    stat = np.nan_to_num(stat, nan=0.0, posinf=1e6, neginf=-1e6)
    p = np.nan_to_num(p, nan=1.0)
    return stat, p


def _merge(z, pc, initial):
    """Merge the least-separated pair until each pair has >=100 DE genes."""
    labels = initial.copy()
    history = []
    while True:
        unique = np.unique(labels)
        groups = {int(i): np.flatnonzero(labels == i) for i in unique}
        summaries = {i: _moments(z, g) for i, g in groups.items()}
        if len(unique) < 2:
            break
        pairs = []
        for i, a in enumerate(unique):
            for b in unique[i + 1 :]:
                a, b = int(a), int(b)
                _, p = _welch(summaries[a], summaries[b])
                n_de = int(np.count_nonzero(p < 1 / len(z)))
                dist = float(
                    np.linalg.norm(
                        pc[groups[a]].mean(axis=0) - pc[groups[b]].mean(axis=0)
                    )
                )
                pairs.append((n_de, dist, a, b))
        n_de, _, a, b = min(pairs)
        if n_de >= 100:
            break
        labels[labels == b] = a
        history.append({"kept": a, "merged": b, "bonferroni_de": n_de})
    # New labels are ordered by the first original cell in each cluster.
    groups = sorted(
        (np.flatnonzero(labels == i) for i in np.unique(labels)), key=lambda a: a[0]
    )
    final = np.empty_like(initial)
    for i, group in enumerate(groups):
        final[group] = i
    return final, history


@build(config=BuildConfig)
def reconstruct_dixit_states(context: StageContext[BuildConfig]) -> None:
    """Fit states independently on wild-type K562 data and publish gene signatures."""
    with context.input_file("wild_type_counts").open() as stream:
        cells, genes, symbols, counts, totals = _read_counts(stream)
    with threadpool_limits(limits=4):
        z, pca_z, top = _z_expression(counts, totals)
        pca = PCA(n_components=50, svd_solver="randomized", random_state=SEED)
        scores = pca.fit_transform(pca_z)
        # Authors' DC example clusters unweighted cell singular vectors.
        pc = scores[:, :10] / pca.singular_values_[:10]
        initial, k, sizes = _partition(pc)
        labels, merge_history = _merge(z, pc, initial)
    states = np.unique(labels)
    if len(states) < 2:
        raise ValueError("No distinct reconstructed states")
    effects, ts, qs = [], [], []
    for state in states:
        a, b = (
            _moments(z, np.flatnonzero(labels == state)),
            _moments(z, np.flatnonzero(labels != state)),
        )
        t, p = _welch(a, b)
        effects.append(a[1] - b[1])
        ts.append(t)
        qs.append(false_discovery_control(p, method="bh"))
    with context.outputs["state_signatures"].open("wb") as stream:
        np.savez_compressed(
            stream,
            gene_ids=genes,
            symbols=symbols,
            states=states,
            mean_z_difference=np.stack(effects),
            welch_t=np.stack(ts),
            bh_q=np.stack(qs),
            cell_barcodes=cells,
            labels=labels,
            initial_labels=initial,
            pca_gene_ids=genes[top],
        )
    with context.outputs["state_assignments"].open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        w = csv.writer(stream)
        w.writerow(
            ("cell_barcode", "initial_infomap", "reconstructed_state", "library_size")
        )
        w.writerows(zip(cells, initial, labels, totals, strict=True))
    audit = {
        "source": GEO_URL,
        "source_sha256": GEO_SHA256,
        "n_cells": len(cells),
        "n_expressed_features": len(genes),
        "n_pca_genes": len(top),
        "pca_explained_variance_ratio": pca.explained_variance_ratio_.tolist(),
        "seed": SEED,
        "k_grid_initial_counts": sizes,
        "selected_k": k,
        "initial_states": len(np.unique(initial)),
        "merge_history": merge_history,
        "final_state_sizes": np.bincount(labels).tolist(),
    }
    with context.outputs["reconstruction_audit"].open("w", encoding="utf-8") as stream:
        json.dump(audit, stream, indent=2)
    print(json.dumps(audit), flush=True)


def _correlation(x, y):
    """Spearman correlation matrix with average tied ranks and centered ranks."""
    a = rankdata(x, method="average", axis=1)
    b = rankdata(y, method="average", axis=1)
    a -= a.mean(axis=1, keepdims=True)
    b -= b.mean(axis=1, keepdims=True)
    return (a @ b.T) / (
        np.linalg.norm(a, axis=1)[:, None] * np.linalg.norm(b, axis=1)[None, :]
    )


@build(config=BuildConfig)
def compare_dixit_gene_states(context: StageContext[BuildConfig]) -> None:
    """Compare fixed BAMI program weights with independently derived gene effects."""
    with (
        context.input_file("fit").open() as stream,
        np.load(stream, allow_pickle=False) as fit,
    ):
        weights, genes, ids = (
            fit["programs"],
            fit["gene_ids"],
            fit["retained_cluster_ids"],
        )
    with (
        context.input_file("state_signatures").open() as stream,
        np.load(stream, allow_pickle=False) as ref,
    ):
        reference = {
            k: ref[k]
            for k in ("gene_ids", "states", "mean_z_difference", "welch_t", "symbols")
        }
    if weights.shape != (25, 2000) or len(set(genes.tolist())) != 2000:
        raise ValueError("Unexpected BAMI consensus artifact")
    lookup = {str(g): i for i, g in enumerate(reference["gene_ids"])}
    matched = [
        (i, lookup[str(g).split(".")[0]])
        for i, g in enumerate(genes)
        if str(g).split(".")[0] in lookup
    ]
    if len(matched) < 1000:
        raise ValueError("Insufficient gene overlap")
    a, b = np.asarray(matched).T
    rho = _correlation(weights[:, a], reference["mean_z_difference"][:, b])
    rho_t = _correlation(weights[:, a], reference["welch_t"][:, b])
    if np.any(~np.isfinite(rho)) or np.any(~np.isfinite(rho_t)):
        raise ValueError("Undefined correlation")
    states = reference["states"]
    with context.outputs["gene_similarity"].open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        w = csv.writer(stream)
        w.writerow(
            (
                "program_id",
                "reconstructed_state",
                "shared_genes",
                "spearman_mean_z_difference",
                "spearman_welch_t",
            )
        )
        w.writerows(
            (int(ids[i]), int(s), len(a), rho[i, j], rho_t[i, j])
            for i in range(len(ids))
            for j, s in enumerate(states)
        )
    with context.outputs["shared_genes"].open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        w = csv.writer(stream)
        w.writerow(("bami_gene_id", "dixit_gene_id", "symbol"))
        w.writerows(
            zip(
                genes[a], reference["gene_ids"][b], reference["symbols"][b], strict=True
            )
        )
    fig = Figure(
        figsize=(max(8, len(states) * 0.85), 13.5), dpi=160, layout="constrained"
    )
    FigureCanvasAgg(fig)
    ax = fig.subplots()
    span = max(0.4, float(np.abs(rho).max()))
    heat = ax.imshow(rho, cmap="RdBu_r", vmin=-span, vmax=span, aspect="auto")
    ax.set_xticks(range(len(states)), [f"R{s}" for s in states])
    ax.set_yticks(range(len(ids)), [str(i) for i in ids])
    ax.set_xlabel("Reconstructed Dixit wild-type state (new IDs)")
    ax.set_ylabel("BAMI cNMF cluster ID")
    ax.set_title(f"Gene-level correspondence | {len(a):,} shared Ensembl genes")
    for i in range(len(ids)):
        for j in range(len(states)):
            ax.text(
                j,
                i,
                f"{rho[i, j]:.2f}",
                ha="center",
                va="center",
                fontsize=8,
                color="white" if abs(rho[i, j]) > span * 0.65 else "#18212a",
            )
    fig.colorbar(heat, ax=ax, shrink=0.7).set_label("Spearman rank correlation")
    image = BytesIO()
    fig.savefig(image, format="png", facecolor="white")
    with context.outputs["gene_heatmap"].open("wb") as stream:
        stream.write(image.getvalue())
