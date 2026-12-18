"""Plot between-restart agreement and coverage from the saved diagnostics."""

import csv
from pathlib import Path
from statistics import median

import matplotlib.pyplot as plt

folder = Path(__file__).resolve().parent
with (folder / "control_program_diagnostics.csv").open() as stream:
    rows = sorted(csv.DictReader(stream), key=lambda row: -float(row["mean_cosine"]))

ink, muted, accent = "#182E43", "#506579", "#007A70"
middle = median(float(row["mean_cosine"]) for row in rows)
fig = plt.figure(figsize=(11.6, 8.1), facecolor="white")
ax = fig.add_axes((0.449, 0.096, 0.36, 0.707))
ax.set(xlim=(0.645, 0.905), ylim=(len(rows) - 0.5, -0.5), yticks=[])
ax.set_xticks([0.65, 0.70, 0.75, 0.80, 0.85, 0.90])
ax.xaxis.tick_top()
ax.tick_params(length=0, pad=6, colors=muted, labelsize=10)
ax.spines[:].set_visible(False)
ax.grid(axis="x", color="#CEDAE3", linewidth=0.7)
ax.axvline(middle, color=muted, linewidth=1, linestyle=(0, (3, 3)))

fig.text(
    0.037, 0.942, "K562  /  CONTROL PROGRAMS", size=10, color=accent, weight="bold"
)
fig.text(
    0.037,
    0.886,
    "Six programs returned in all 12 restarts",
    size=22,
    color=ink,
    weight="bold",
)
for x, title in [
    (0.037, "ID"),
    (0.10, "Highest-weight genes"),
    (0.45, "Mean cosine across restarts"),
    (0.885, "Restarts"),
]:
    fig.text(x, 0.844, title, size=11, weight="bold", color=ink)

for i, row in enumerate(rows):
    cosine = float(row["mean_cosine"])
    count = round(float(row["restart_coverage"]) * 12)
    full = count == 12
    color = accent if full else muted
    y = fig.transFigure.inverted().transform(ax.transData.transform((0, i)))[1]
    genes = ", ".join(row["top_genes"].split(", ")[:3])
    fig.text(
        0.037, y, row["program_id"], size=10.5, color=ink, va="center", weight="bold"
    )
    fig.text(0.10, y, genes, size=10.5, color=ink, va="center")
    ax.plot(cosine, i, "o", ms=8, color=color, mfc=color if full else "white", mew=1.5)
    fig.text(0.826, y, f"{cosine:.3f}", size=10, color=ink, va="center", ha="left")
    fig.text(
        0.922,
        y,
        f"{count}/12",
        size=10.5,
        color=color,
        weight="bold" if full else "normal",
        va="center",
        ha="center",
    )

fig.text(
    0.037,
    0.055,
    f"Filled dots indicate full coverage. The dashed line marks the median cosine of {middle:.3f}.",
    color=muted,
    size=10,
)
fig.text(
    0.037,
    0.029,
    "Higher cosine means closer agreement in gene weights. Each row represents one retained cluster.",
    color=muted,
    size=10,
)
fig.savefig(folder / "stability.png", dpi=180)
