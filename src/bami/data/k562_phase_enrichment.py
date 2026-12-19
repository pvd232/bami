"""Compare consensus programs against published K562 cell-cycle phases."""

from csv import DictReader, writer
from io import StringIO

import numpy as np
from scipy.stats import false_discovery_control, mannwhitneyu
from viper.config import BuildConfig
from viper.stages import StageContext, build

PHASES = ("eG1", "lG1", "G1/S", "S1", "S2", "G2", "G2/M", "M")


@build(config=BuildConfig)
def compare_k562_phases(context: StageContext[BuildConfig]) -> None:
    # 1. Load the existing consensus programs and their ordered gene axis.
    with (
        context.input_file("fit").open() as source,
        np.load(source, allow_pickle=False) as fit,
    ):
        programs = fit["programs"]
        gene_ids = fit["gene_ids"]
        cluster_ids = fit["retained_cluster_ids"]

    if (
        programs.ndim != 2
        or programs.shape[0] == 0
        or programs.shape[1] != 2000
        or cluster_ids.shape != (programs.shape[0],)
        or gene_ids.shape != (2000,)
    ):
        raise ValueError("Unexpected consensus program dimensions")

    # 2. Load the published Pulver gene-level reference.
    with context.input_file("pulver").open() as source:
        text = source.read().decode("utf-8")
    with StringIO(text, newline="") as stream:
        reference = {row["ensembl"]: row for row in DictReader(stream)}

    # 3. Restrict the background to genes measured in both studies.
    shared = np.array([gene in reference for gene in gene_ids])
    weights = programs[:, shared]
    shared_genes = gene_ids[shared]

    results = []

    # 4. Compare each program against each published cell-cycle phase.
    for phase in PHASES:
        membership = np.array(
            [
                reference[gene]["rhythmic"] == "True"
                and reference[gene]["phase_assigned"] == phase
                for gene in shared_genes
            ]
        )

        n_phase = int(membership.sum())
        n_other = int((~membership).sum())

        if min(n_phase, n_other) == 0:
            raise ValueError(f"Empty comparison group: {phase}")

        for cluster_id, program in zip(cluster_ids, weights, strict=True):
            test = mannwhitneyu(
                program[membership],
                program[~membership],
                alternative="greater",
                method="asymptotic",
            )

            # Probability that a phase gene receives a larger weight,
            # with half credit for ties.
            auc = float(test.statistic) / (n_phase * n_other)

            results.append(
                (
                    int(cluster_id),
                    phase,
                    n_phase,
                    n_other,
                    auc,
                    2 * auc - 1,
                    float(test.pvalue),
                )
            )

    # 5. Apply Benjamini–Hochberg correction across all program–phase comparisons.
    adjusted = false_discovery_control(
        [row[-1] for row in results],
        method="bh",
    )

    # 6. Publish the complete comparison table.
    with context.outputs["phase_enrichment"].open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        csv = writer(stream)
        csv.writerow(
            (
                "cluster_id",
                "phase",
                "n_phase_genes",
                "n_background_genes",
                "auc",
                "rank_biserial",
                "pvalue",
                "padj",
            )
        )

        csv.writerows(
            (*row, float(q)) for row, q in zip(results, adjusted, strict=True)
        )
