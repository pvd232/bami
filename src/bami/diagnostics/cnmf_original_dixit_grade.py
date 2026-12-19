"""Grade the original published 19-program control bank against Dixit states."""

import json

import numpy as np
from viper.config import DiagnosticConfig
from viper.stages import StageContext, diagnostic

from bami.diagnostics.cnmf_dixit_grade import (
    REFERENCES,
    ConsensusBank,
    SignatureGrades,
    align_gene_axes,
    gene_axis,
    grade_programs,
    rank_correlations,
    read_archive,
    read_reference,
)

SOURCE_RUN = "01M9T4BSFRVMK5YZMV0935DDT6"
SOURCE_STAGE = "fit_control_programs"
SOURCE_DIGEST = "04a3cd33a7e4d409ed10d66f0ad3925ede0381767a97bf8a5aea0205673b5acf"


@diagnostic(config=DiagnosticConfig)
def grade_original_control_bank(context: StageContext[DiagnosticConfig]) -> None:
    """Grade the 19 stored retained programs, preserving original cluster IDs."""
    # 1. Read the original preparation artifact, whose program rows correspond
    # exactly to the ordered retained cluster IDs.
    archive = read_archive(context, "original_control_programs", SOURCE_DIGEST)
    programs = archive["programs"]
    genes = gene_axis(archive["gene_ids"])
    retained = archive["retained_cluster_ids"]
    assignments = archive["cluster_assignments"]
    if programs.shape != (19, 2000) or len(genes) != 2000:
        raise ValueError("Unexpected original program dimensions")
    if retained.shape != (19,) or retained.dtype.kind not in "iu":
        raise ValueError("Unexpected retained program axis")
    if assignments.shape != (12, 30) or assignments.dtype.kind not in "iu":
        raise ValueError("Unexpected original assignment inventory")

    # 2. Check the original coverage policy against distinct restart counts.
    labels = assignments.astype(np.int64)
    if not np.array_equal(assignments, labels) or np.any((labels < 0) | (labels >= 30)):
        raise ValueError("Invalid original cluster label")
    counts = (labels[:, :, None] == np.arange(30)).any(axis=1).sum(axis=0)
    expected = np.flatnonzero(10 * counts >= 84)
    if not np.array_equal(retained, expected):
        raise ValueError("Retained identities disagree with archived restart coverage")
    ids = tuple(int(index) for index in retained)
    bank = ConsensusBank(centers=programs, genes=genes, covered=tuple(range(len(ids))))

    # 3. Evaluate each reference using the original stored program weights.
    # The fixed common gene intersection and exact rank cosine are shared
    # with all other historical grading. The stored bank has no all-cluster
    # rows, so report the actual retained population once.
    comparisons: dict[str, SignatureGrades] = {}
    for label, source in REFERENCES.items():
        reference = read_reference(context, label, source["sha256"])
        left, right = align_gene_axes(bank, reference)
        selected = programs[:, left]
        mean_z = rank_correlations(selected, reference.mean_z_difference[:, right])
        welch_t = rank_correlations(selected, reference.welch_t[:, right])
        result: SignatureGrades = {
            "mean_z_difference": grade_programs(context, mean_z, ids, reference.states),
            "welch_t": grade_programs(context, welch_t, ids, reference.states),
        }
        comparisons[label] = result
        score = result["mean_z_difference"]["reference_one_to_one"]
        print(f"{label}/original_19_programs: {score['value']:.6f}", flush=True)

    # 4. Preserve both signature grades, the exact original row identities,
    # and every reference and interval measurement.
    report = {
        "run_id": SOURCE_RUN,
        "stage_id": SOURCE_STAGE,
        "sha256": SOURCE_DIGEST,
        "program_ids": list(ids),
        "grades": comparisons,
    }
    context.outputs["grade"].write_text(json.dumps(report, separators=(",", ":")))
