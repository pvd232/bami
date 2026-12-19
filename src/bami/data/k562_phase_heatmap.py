"""Render the full K562 phase-enrichment matrix from its saved CSV artifact."""

from csv import DictReader
from io import BytesIO, StringIO

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.k562_phase_enrichment import PHASES


def render_phase_heatmap(csv_text: str) -> bytes:
    """Encode AUC as color and mark BH-adjusted p-values below 0.05."""
    rows = list(DictReader(StringIO(csv_text, newline="")))
    clusters = sorted({int(row["cluster_id"]) for row in rows})
    by_pair = {(int(row["cluster_id"]), row["phase"]): row for row in rows}
    count = len(clusters) * len(PHASES)
    if not clusters or len(rows) != count or len(by_pair) != count:
        raise ValueError("Expected one row per program and phase")

    auc = np.array([[float(by_pair[c, p]["auc"]) for p in PHASES] for c in clusters])
    adjusted = np.array(
        [[float(by_pair[c, p]["padj"]) for p in PHASES] for c in clusters]
    )
    if not (
        np.isfinite(auc).all()
        and np.isfinite(adjusted).all()
        and ((0 <= auc) & (auc <= 1)).all()
        and ((0 <= adjusted) & (adjusted <= 1)).all()
    ):
        raise ValueError("Invalid AUC or adjusted p-value")

    # Center the color scale at the null AUC, preserving the full observed range.
    span = max(0.25, float(np.max(np.abs(auc - 0.5))))
    fig = Figure(
        figsize=(9.6, max(10.5, 0.50 * len(clusters) + 1.0)),
        dpi=160,
        layout="constrained",
    )
    FigureCanvasAgg(fig)
    ax = fig.subplots()
    heat = ax.imshow(
        auc, cmap="RdBu_r", vmin=0.5 - span, vmax=0.5 + span, aspect="auto"
    )
    phase_counts = [int(by_pair[clusters[0], p]["n_phase_genes"]) for p in PHASES]
    ax.set_xticks(
        range(len(PHASES)),
        [f"{p}\n(n={n})" for p, n in zip(PHASES, phase_counts, strict=True)],
    )
    ax.set_yticks(range(len(clusters)), [str(c) for c in clusters])
    ax.tick_params(length=0)
    ax.set_xlabel("Pulver cell-cycle phase (matched genes)")
    ax.set_ylabel("Original cNMF cluster ID")
    ax.set_title("K562 consensus programs versus cell-cycle phases", pad=15)
    for i, c in enumerate(clusters):
        for j, p in enumerate(PHASES):
            value = float(auc[i, j])
            mark = "*" if adjusted[i, j] < 0.05 else ""
            ax.text(
                j,
                i,
                f"{value:.2f}{mark}",
                ha="center",
                va="center",
                fontsize=9,
                color="white" if abs(value - 0.5) > 0.63 * span else "#18212a",
                fontweight="bold" if mark else "normal",
            )
    bar = fig.colorbar(heat, ax=ax, shrink=0.75, pad=0.025)
    bar.set_label("AUC (0.5 = equal ranking)")
    fig.supxlabel(f"* BH-adjusted p < 0.05 across {count} comparisons", fontsize=10)
    out = BytesIO()
    fig.savefig(out, format="png", facecolor="white")
    return out.getvalue()


@build(config=BuildConfig)
def build_phase_heatmap(context: StageContext[BuildConfig]) -> None:
    """Publish a visualization of the authenticated enrichment table."""
    with context.input_file("phase_enrichment").open() as stream:
        csv_text = stream.read().decode("utf-8")
    with context.outputs["phase_heatmap"].open("wb") as stream:
        stream.write(render_phase_heatmap(csv_text))
