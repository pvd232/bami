"""Compare BAMI program-rank effects to Dixit signed GO enrichment profiles."""

from csv import writer
from io import BytesIO

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from scipy.stats import mannwhitneyu, spearmanr
from viper.config import BuildConfig
from viper.stages import StageContext, build


@build(config=BuildConfig)
def compare_dixit_states(context: StageContext[BuildConfig]) -> None:
    """Compute all program-term effects and all 225 descriptive state similarities."""
    with (
        context.input_file("fit").open() as stream,
        np.load(stream, allow_pickle=False) as fit,
    ):
        weights = fit["programs"]
        genes = fit["gene_ids"]
        ids = fit["retained_cluster_ids"]
    with (
        context.input_file("membership").open() as stream,
        np.load(stream, allow_pickle=False) as go,
    ):
        if not np.array_equal(genes, go["gene_ids"]):
            raise ValueError("Gene axes differ")
        bg = go["background"]
        memberships = go["membership"]
        labels = go["term_labels"]
        go_ids = go["go_ids"]
        dixit = go["dixit_scores"]
        states = go["dixit_states"]
    if weights.shape != (25, 2000) or dixit.shape != (len(labels), 9):
        raise ValueError("Unexpected comparison dimensions")

    # Rank-biserial effects use all program weights and have a signed scale.
    effects = np.empty((len(ids), len(labels)), dtype=np.float64)
    counts = []
    for t, member in enumerate(memberships):
        other = bg & ~member
        n, m = int(member.sum()), int(other.sum())
        if min(n, m) < 5:
            raise ValueError("Insufficient comparison groups")
        u = mannwhitneyu(
            weights[:, member], weights[:, other], axis=1, method="asymptotic"
        ).statistic
        effects[:, t] = 2 * np.asarray(u) / (n * m) - 1
        counts.append((n, m))

    with context.outputs["program_go_effects"].open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        out = writer(stream)
        out.writerow(
            ("cluster_id", "go_id", "dixit_term", "n_term", "n_other", "rank_biserial")
        )
        for i, identifier in enumerate(ids):
            for t, label in enumerate(labels):
                out.writerow(
                    (int(identifier), go_ids[t], label, *counts[t], effects[i, t])
                )

    # Correlate signed effect size with the published signed GO score.
    # Secondary analysis restricts to nonzero published entries.
    similarity = np.empty((len(ids), len(states)))
    records = []
    for i, identifier in enumerate(ids):
        for j, state in enumerate(states):
            reference = dixit[:, j]
            estimate = float(spearmanr(effects[i], reference).statistic)
            if not np.isfinite(estimate):
                raise ValueError("Undefined primary similarity")
            similarity[i, j] = estimate
            selected = reference != 0
            n = int(selected.sum())
            sensitivity = None
            if (
                n >= 5
                and len(np.unique(reference[selected])) > 1
                and len(np.unique(effects[i, selected])) > 1
            ):
                sensitivity = float(
                    spearmanr(effects[i, selected], reference[selected]).statistic
                )
            records.append(
                (int(identifier), state, len(labels), estimate, n, sensitivity)
            )
    with context.outputs["state_similarity"].open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        out = writer(stream)
        out.writerow(
            (
                "cluster_id",
                "dixit_state",
                "n_terms",
                "spearman_rho",
                "nonzero_terms",
                "nonzero_rho",
            )
        )
        out.writerows(records)

    span = max(0.5, float(np.abs(similarity).max()))
    fig = Figure(figsize=(10.0, 13.5), dpi=160, layout="constrained")
    FigureCanvasAgg(fig)
    ax = fig.subplots()
    heat = ax.imshow(similarity, cmap="RdBu_r", vmin=-span, vmax=span, aspect="auto")
    ax.set_xticks(range(len(states)), [str(s).replace("cluster-", "") for s in states])
    ax.set_yticks(range(len(ids)), [str(i) for i in ids])
    ax.set_xlabel("Dixit K562 state ID")
    ax.set_ylabel("Clipping-arm cNMF cluster ID")
    ax.set_title(f"K562 programs versus Dixit states | {len(labels)} shared GO terms")
    for i in range(len(ids)):
        for j in range(len(states)):
            value = similarity[i, j]
            ax.text(
                j,
                i,
                f"{value:.2f}",
                ha="center",
                va="center",
                fontsize=8.5,
                color="white" if abs(value) > span * 0.63 else "#18212a",
            )
    fig.colorbar(heat, ax=ax, shrink=0.7, pad=0.025).set_label(
        "Spearman rank correlation"
    )
    fig.supxlabel(
        "Descriptive association across overlapping ontology terms", fontsize=10
    )
    png = BytesIO()
    fig.savefig(png, format="png", facecolor="white")
    with context.outputs["dixit_heatmap"].open("wb") as stream:
        stream.write(png.getvalue())
