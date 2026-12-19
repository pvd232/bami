"""Grade archived density and factorial preprocessing banks on one reference axis."""

import json
from dataclasses import dataclass
from typing import Literal

import numpy as np
import torch
from viper.config import DiagnosticConfig
from viper.stages import StageContext, diagnostic

from bami.diagnostics.cnmf_dixit_grade import (
    REFERENCES,
    ConsensusBank,
    CoverageGrades,
    compare_bank,
    gene_axis,
    read_archive,
    read_consensus,
    read_reference,
)
from bami.diagnostics.cnmf_filter_scores import FIT_DIGESTS
from bami.diagnostics.exact_kmeans import PackedCandidates


@dataclass(frozen=True)
class CandidateSource:
    """Identify one factorial fit's immutable artifact and producer snapshot."""

    digest: str
    stage_snapshot: str


# The original 12-restart, 30-component factorial experiment retained
# normalized candidate rows and their cluster identities, but omitted centers.
FACTORIAL_RUN = "01MA6FWJRNNB73PBVV64BGYM6B"
FACTORIAL_SOURCES = {
    "remove_intercept_minimum_shift": CandidateSource(
        digest="a279fa37d78cdd53cc8d2951b4b88e59bd858da4fe3226bb7a42d8b6bdf04b65",
        stage_snapshot="55e55459db2d781a83d85fa0299a11cd96aeee6ffd56fc58b31742551b670e1e",
    ),
    "preserve_intercept_minimum_shift": CandidateSource(
        digest="5c3727655985a08f1b2d094d8cf71a1dd9044213f89108e7456bf84c6805efb3",
        stage_snapshot="4438a6858081ffc1c8c7dbf5c697d8722fe10569b6265d6bd5a09c7fc2ff1946",
    ),
    "remove_intercept_clip": CandidateSource(
        digest="ad810a0fc4ecdd2e1d8ce8efa1d4bf708662fb2b18bcd9b2714b56f15e6d9ef0",
        stage_snapshot="4d66d978af125aaa0acf8a3fb052304b422e2fe15506c8542ffe53f48d684897",
    ),
    "preserve_intercept_clip": CandidateSource(
        digest="cd9485d49b7b617b7cfda315d5ade925af1df18d98c45b122a2b8d0d934e079b",
        stage_snapshot="f9c603db7fe3a95b291b9e5442f150f8c0e01b3bc5c877a202aff143d73f29bd",
    ),
}
INPUT_DIGESTS: dict[str, str] = {
    **FIT_DIGESTS,
    **{name: source.digest for name, source in FACTORIAL_SOURCES.items()},
    **{name: source["sha256"] for name, source in REFERENCES.items()},
}


def read_factorial_consensus(
    context: StageContext[DiagnosticConfig],
    name: str,
    source: CandidateSource,
) -> ConsensusBank:
    r"""Reconstruct rounded centroids using the saved, fixed cluster membership.

    The archive contains H in R^(R x K x p), with R=12 restarts,
    K=30 candidates per restart, and p=2000 ordered gene coordinates.
    A[r,k] is the original cluster ID of row H[r,k,:].

    For cluster c, C[c,j] is the binary32 round-to-nearest-even of
    sum(H[r,k,j] for (r,k) with A[r,k]=c) / |{(r,k): A[r,k]=c}|.

    The integer GPU reduction is order independent. This reconstructs
    a centroid for the archived membership rather than claiming byte
    identity with an earlier sklearn centroid or refitting the bank.
    """
    archive = read_archive(context, name, source.digest)
    programs = archive["programs"]
    assignments = archive["assignments"]
    genes = gene_axis(archive["gene_ids"])
    if programs.shape != (12, 30, 2000) or programs.dtype != np.float32:
        raise ValueError(f"Unexpected candidate tensor: {name}")
    if len(genes) != 2000 or assignments.shape != (12, 30):
        raise ValueError(f"Unexpected gene or assignment axis: {name}")
    if assignments.dtype.kind not in "iu":
        raise ValueError(f"Expected integral assignments: {name}")
    label_ids = assignments.astype(np.int64)
    if not np.array_equal(assignments, label_ids) or np.any(
        (label_ids < 0) | (label_ids >= 30)
    ):
        raise ValueError(f"Invalid cluster IDs: {name}")

    # Transfer the archived tensor once; reduce the exact integer limbs
    # for each original label on CUDA. Preserve the original cluster IDs.
    candidates_gpu = torch.from_numpy(programs.reshape(360, 2000)).to("cuda")
    labels_gpu = torch.from_numpy(label_ids.ravel()).to("cuda")
    packed = PackedCandidates.prepare(candidates_gpu)
    centers_gpu, counts_gpu = packed.centers(labels_gpu, 30)
    if bool((counts_gpu == 0).any().item()):
        raise ValueError(f"Empty cluster in archived membership: {name}")

    # Only the final program bank returns to the CPU for exact rank products.
    centers = centers_gpu.cpu().numpy()
    restart_counts = (label_ids[:, :, None] == np.arange(30)).any(axis=1).sum(axis=0)
    covered = tuple(int(index) for index in np.flatnonzero(10 * restart_counts >= 84))
    if not covered:
        raise ValueError(f"No covered programs: {name}")
    return ConsensusBank(centers=centers, genes=genes, covered=covered)


@diagnostic(config=DiagnosticConfig)
def grade_historical_banks(context: StageContext[DiagnosticConfig]) -> None:
    """Grade the same eight frozen banks against both K562 resolutions."""
    banks: dict[str, ConsensusBank] = {}
    kinds: dict[str, Literal["stored_centers", "reconstructed_centers"]] = {}

    # 1. Read the four original density-screen consensus artifacts.
    for name, digest in FIT_DIGESTS.items():
        banks[name] = read_consensus(context, name, digest)
        kinds[name] = "stored_centers"

    # 2. Reconstruct the four preprocessing banks from fixed assignments.
    for name, source in FACTORIAL_SOURCES.items():
        banks[name] = read_factorial_consensus(context, name, source)
        kinds[name] = "reconstructed_centers"

    # 3. Compare against both independently reconstructed reference resolutions.
    # The existing comparison checks the 1,841-gene intersection and
    # independently checks the optimal assignment with interval bounds.
    report: dict[str, dict[str, CoverageGrades]] = {}
    for label, source in REFERENCES.items():
        reference = read_reference(context, label, source["sha256"])
        comparisons: dict[str, CoverageGrades] = {}
        for name, bank in banks.items():
            grade = compare_bank(context, bank, reference)
            comparisons[name] = grade
            all_score = grade["all"]["mean_z_difference"]["reference_one_to_one"]
            covered_score = grade["covered"]["mean_z_difference"][
                "reference_one_to_one"
            ]
            print(
                f"{label}/{name}: all={all_score['value']:.6f}, "
                f"covered={covered_score['value']:.6f}",
                flush=True,
            )
        report[label] = comparisons

    # 4. Retain every interval, matching, reference identity, and metric reference.
    result = {"bank_identity": kinds, "input_sha256": INPUT_DIGESTS, "grades": report}
    context.outputs["grade"].write_text(json.dumps(result, separators=(",", ":")))
