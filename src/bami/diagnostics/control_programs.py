"""Characterize consensus gene programs and their stability across restarts."""

import csv
import json

import numpy as np
from numpy.typing import NDArray
from pydantic import Field
from viper.config import DiagnosticConfig
from viper.stages import StageContext, diagnostic

from bami.diagnostics.control_programs import (
    ControlProgramDiagnosticConfig,
    inspect_control_programs,
)
class ControlProgramDiagnosticConfig(DiagnosticConfig):
    """Diagnostics configuration for control programs ."""

    top_genes: int = Field(
        default=10,
        gt=0,
        description="Number of highest-weight genes reported per program.",
    )


def program_consistency(
    candidates: NDArray[np.float32],
    members: NDArray[np.bool_],
) -> float:
    """Average candidate cosine similarity across distinct restart pairs.

    Parameters
    ----------
    candidates : (restarts, programs_per_restart, genes)
        L2-normalized candidate gene programs.
    members : (restarts, programs_per_restart)
        Membership mask for one consensus cluster.

    Returns
    -------
    float
        Mean cross-restart cosine similarity, weighting each represented
        restart pair equally.
    """
    # Identify restarts contributing at least one candidate.
    restarts = np.flatnonzero(members.any(axis=1))

    if len(restarts) < 2:
        return float("nan")

    # Average candidates within each represented restart.
    restart_means = np.stack(
        [candidates[r, members[r]].mean(axis=0, dtype=np.float64) for r in restarts]
    )

    # Each entry averages candidate cosines between two restarts.
    similarities = restart_means @ restart_means.T

    # Select each distinct restart pair once.
    pairs = np.triu_indices(len(restarts), k=1)

    return float(similarities[pairs].mean())


@diagnostic(config=ControlProgramDiagnosticConfig)
def inspect_control_programs(
    context: StageContext[ControlProgramDiagnosticConfig],
) -> None:
    """Report dominant genes and restart consistency for retained programs."""

    # 1. Read the consensus programs and their candidate assignments.
    with (
        context.input_file("control_programs").open() as stream,
        np.load(stream) as fit,
    ):
        programs = fit["programs"]
        gene_ids = fit["gene_ids"]
        candidates = fit["normalized_restart_programs"]
        assignments = fit["cluster_assignments"]
        retained_ids = fit["retained_cluster_ids"]
        coverage = fit["restart_coverage"]

    # 2. Recover gene symbols in the original control-panel order.
    panel = json.loads(context.input_file("control_panel").read_text())

    if not np.array_equal(gene_ids, panel["gene_ids"]):
        raise ValueError("Control panel and fitted gene IDs differ")

    symbols = np.asarray(panel["gene_symbols"])

    if symbols.shape != gene_ids.shape:
        raise ValueError("Gene symbols and gene IDs differ in length")

    if context.config.top_genes > programs.shape[1]:
        raise ValueError("Requested gene count exceeds the control panel")

        # 3. Rank genes by descending weight within each retained program.
    top_genes = np.argsort(
        -programs,
        axis=1,
        kind="stable",
    )[:, : context.config.top_genes]

    # 4. Save one diagnostic record per retained consensus program.
    destination = context.outputs["report"]
    destination.parent.mkdir(parents=True, exist_ok=True)

    with destination.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")

        writer.writerow(
            (
                "program_id",
                "restart_coverage",
                "candidate_count",
                "mean_cosine",
                "top_genes",
            )
        )

        for row, cluster_id in enumerate(retained_ids):
            members = assignments == cluster_id
            consistency = program_consistency(candidates, members)

            genes = ", ".join(symbols[top_genes[row]])

            writer.writerow(
                (
                    int(cluster_id),
                    float(coverage[cluster_id]),
                    int(members.sum()),
                    consistency,
                    genes,
                )
            )
