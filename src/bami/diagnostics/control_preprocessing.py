"""Compare nuisance-correction transformations using paired NMF restarts."""

import json
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
from typing import Literal

import numpy as np
import torch
from numpy.typing import NDArray
from viper.config import DiagnosticConfig
from viper.metrics import metric, observation
from viper.stages import StageContext, build, diagnostic

from bami.data.control_programs import (
    ControlProgramFitConfig,
    _fit_nmf_restarts,
    _regress_control_expression,
    _shift_residuals_for_nmf,
    build_control_program_consensus,
)
from bami.diagnostics import portable_reference as reference
from bami.diagnostics.restart_panel import Group, Key, enumerate_entries
from bami.diagnostics.restart_similarity import (
    Interval,
    group_similarity,
    mean,
    restart_summary,
)
from bami.proofs import PopulationRate, RestartCoverage


@dataclass(frozen=True)
class CandidateFit:
    """Candidate programs and identities from one preprocessing arm."""

    programs: NDArray[np.float32]
    assignments: NDArray[np.int32]
    cell_ids: NDArray[np.str_]
    gene_ids: NDArray[np.str_]
    seed: int
    initial_rng_sha256: str
    iterations: int


@dataclass(frozen=True)
class SeparationComparison:
    """True cosine separation for one eligible comparison."""

    key: Key
    groups: tuple[Group, ...]
    same: Interval
    swapped: Interval
    gap: Interval


class PreprocessingFitConfig(ControlProgramFitConfig):
    """Select the transformation applied before NMF."""

    preprocessing: Literal[
        "minimum_shift",
        "preserve_intercept_clip",
    ] = "minimum_shift"


@build(config=PreprocessingFitConfig)
def fit_preprocessing_arm(
    context: StageContext[PreprocessingFitConfig],
) -> None:
    """Fit paired candidate programs under one preprocessing condition."""

    # 1. Recover the same control cells and gene panel for both arms.
    with (
        context.input_file("control_expression").open() as stream,
        np.load(stream, allow_pickle=False) as archive,
    ):
        expression = archive["expression"]
        cell_ids = archive["cell_ids"]
        gene_ids = archive["gene_ids"]

    with (
        context.input_file("control_nuisance_variables").open() as stream,
        np.load(stream, allow_pickle=False) as archive,
    ):
        nuisance = archive["z_ctrl_nuisance"]
        nuisance_cell_ids = archive["nuisance_cell_ids"]

    if not np.array_equal(cell_ids, nuisance_cell_ids):
        raise ValueError("Control cell identities differ")

    # 2. Fit the identical nuisance regression in both arms.
    C = torch.from_numpy(expression).to("cuda")
    Q = torch.from_numpy(nuisance).to("cuda")

    residuals, coefficients = _regress_control_expression(C, Q)

    # 3. Change only the preprocessing transformation.
    if context.config.preprocessing == "minimum_shift":
        X, _ = _shift_residuals_for_nmf(residuals)

    else:
        # Preserve the intercept and subtract only nuisance variation.
        adjusted = C - Q @ coefficients[1:]
        X = adjusted.clamp_min(0.0)

    del residuals

    # 4. Reset the generator so both arms receive identical initial factors.
    seed = torch.initial_seed()
    torch.manual_seed(seed)

    initial_rng_sha256 = sha256(
        torch.cuda.get_rng_state(X.device).cpu().numpy().tobytes()
    ).hexdigest()

    programs, weights, rmse, iterations = _fit_nmf_restarts(
        X,
        context.config,
    )

    del weights

    # 5. Reuse production clustering, retaining every represented cluster.
    # The diagnostic applies the original 70% coverage threshold afterward.
    clustering_config = context.config.model_copy(
        update={"minimum_restart_coverage": 1 / context.config.n_restarts}
    )

    consensus = build_control_program_consensus(
        programs,
        clustering_config,
        seed=seed,
    )

    # 6. Save candidate programs and their original restart memberships.
    np.savez(
        context.outputs["candidates"],
        cell_ids=cell_ids,
        gene_ids=gene_ids,
        programs=consensus.normalized_restart_programs,
        assignments=consensus.cluster_assignments,
        restart_rmse=rmse.cpu().numpy(),
        iterations=iterations,
        seed=seed,
        initial_rng_sha256=initial_rng_sha256,
    )


@metric(specification=RestartCoverage.remaining)
def retained_cluster_count(
    total: Fraction,
    excluded: Fraction,
) -> Fraction:
    """Count clusters represented in at least 70% of restarts.

    Let A_rk denote the cluster assigned to candidate k in restart r.

    d_c = sum_{r=1}^R 1[exists k: A_rk = c]

    K_retained = sum_{c=1}^K 1[d_c / R >= 0.7]
               = total - excluded
    """
    return total - excluded


@metric(specification=RestartCoverage.remaining)
def complete_cluster_count(
    total: Fraction,
    excluded: Fraction,
) -> Fraction:
    """Count clusters represented in every restart.

    K_complete = sum_{c=1}^K 1[d_c = R]
               = total - excluded
    """
    return total - excluded


@metric(specification=RestartCoverage.mean)
def mean_cluster_coverage(
    observed: Fraction,
    programs: Fraction,
    restarts: Fraction,
) -> Fraction:
    """Measure mean restart coverage across all K clusters.

    Coverage = (1 / (K * R)) * sum_{c=1}^K d_c

    Empty or poorly represented clusters remain in the denominator.
    """
    return observed / (programs * restarts)


def read_candidates(
    context: StageContext[DiagnosticConfig],
    name: str,
) -> CandidateFit:
    """Read candidate programs and their original identities."""

    with (
        context.input_file(name).open() as stream,
        np.load(stream, allow_pickle=False) as archive,
    ):
        return CandidateFit(
            programs=archive["programs"],
            assignments=archive["assignments"],
            cell_ids=archive["cell_ids"],
            gene_ids=archive["gene_ids"],
            seed=int(archive["seed"].item()),
            initial_rng_sha256=str(archive["initial_rng_sha256"].item()),
            iterations=int(archive["iterations"].item()),
        )


@observation
def preprocessing_cosine_summary(
    consistencies: tuple[Interval, ...],
    gaps: tuple[Interval, ...],
) -> dict[str, float]:
    """Measure mean separation and consistency.

    Mean separation = sum(Delta_t) / |T|

    Mean consistency = sum(consistency_c) / K_retained

    Positive comparisons = sum(1[Delta_t > 0])
    Negative comparisons = sum(1[Delta_t < 0])
    Ties = sum(1[Delta_t = 0])
    """
    return restart_summary(consistencies, gaps)


@metric(specification=PopulationRate.rate)
def positive_separation_rate(
    kept: Fraction,
    total: Fraction,
) -> Fraction:
    """Positive separation rate = sum(1[Delta_t > 0]) / |T|."""
    return kept / total


def arm_cosine_scores(
    fit: CandidateFit,
) -> tuple[
    NDArray[np.int64],
    tuple[Interval, ...],
    tuple[SeparationComparison, ...],
]:
    """Construct true cosine comparisons from an independently fitted arm.

    H ∈ R_+^(R × K × p): candidate gene programs.
    A ∈ {0, ..., K-1}^(R × K): candidate cluster assignments.

    For cluster a and restart r, define:

        G_ar = {k ∈ [K] : A_rk = a}

    For represented groups, define:

        S_ab^rs =
            sum_{i∈G_ar} sum_{j∈G_bs} cos(H_ri, H_sj)
            / (|G_ar| * |G_bs|)

    For each eligible comparison (a, b, r, s):

        same    = (S_aa^rs + S_bb^rs) / 2
        swapped = (S_ab^rs + S_ba^rs) / 2
        Delta   = same - swapped
    """

    H = fit.programs
    A = fit.assignments

    if H.shape != (12, 30, 2000) or A.shape != (12, 30):
        raise ValueError("Unexpected candidate dimensions")

    R, K, p = H.shape

    if H.dtype.str != "<f4":
        raise ValueError("Expected little-endian binary32 programs")

    if A.dtype.kind not in "iu" or A.min() < 0 or A.max() >= K:
        raise ValueError("Invalid cluster assignments")

    # 1. Count distinct restarts contributing to each cluster.
    counts = (A[:, :, None] == np.arange(K)).any(axis=1).sum(axis=0, dtype=np.int64)

    # Retain clusters represented in at least 70% of restarts.
    retained = np.flatnonzero(10 * counts >= 7 * R)

    # 2. Reuse BAMI's existing exact true cosine calculator.
    group = group_similarity(row.tobytes() for row in H.reshape(R * K, p))

    # 3. Measure consistency within each retained cluster.
    consistencies: list[Interval] = []

    for c in retained:
        groups = [
            tuple(int(r * K + k) for k in np.flatnonzero(A[r] == c)) for r in range(R)
        ]

        present = [g for g in groups if g]

        consistency = mean(
            group(left, right) for left, right in combinations(present, 2)
        )

        consistencies.append(consistency)

    # 4. Enumerate every unordered pair of retained clusters.
    pairs = tuple(combinations(map(int, retained), 2))

    # A comparison is eligible when both clusters appear
    # in both distinct restarts.
    entries = enumerate_entries(
        tuple(map(int, A.flat)),
        pairs,
        K,
    )

    # 5. Compute the original and swapped assignments.
    comparisons: list[SeparationComparison] = []

    for key, groups in entries:
        a_r, b_r, a_s, b_s = groups

        aa = group(a_r, a_s)
        bb = group(b_r, b_s)
        ab = group(a_r, b_s)
        ba = group(b_r, a_s)

        same = mean((aa, bb))
        swapped = mean((ab, ba))
        separation = same - swapped

        comparisons.append(
            SeparationComparison(
                key=key,
                groups=groups,
                same=same,
                swapped=swapped,
                gap=separation,
            )
        )

    return counts, tuple(consistencies), tuple(comparisons)


@observation
def separation_improvement(
    baseline: tuple[Fraction, Fraction],
    treatment: tuple[Fraction, Fraction],
) -> float:
    """Improvement = mean_separation_clip - mean_separation_shift."""
    return float(reference.decoded((Interval(*treatment) - Interval(*baseline)).word()))


def measure_arm(
    context: StageContext[DiagnosticConfig],
    fit: CandidateFit,
) -> tuple[Interval | None, dict[str, object]]:
    """Record separation and recurrence for one experimental arm."""

    counts, consistencies, comparisons = arm_cosine_scores(fit)

    R, K, _ = fit.programs.shape

    retained = context.evaluate(
        retained_cluster_count,
        K,
        int(np.count_nonzero(10 * counts < 7 * R)),
        require_certified=True,
    )

    complete = context.evaluate(
        complete_cluster_count,
        K,
        int(np.count_nonzero(counts < R)),
        require_certified=True,
    )

    coverage = context.evaluate(
        mean_cluster_coverage,
        int(counts.sum()),
        K,
        R,
        require_certified=True,
    )

    results: dict[str, str] = {
        "retained": retained.ref.digest,
        "complete": complete.ref.digest,
        "coverage": coverage.ref.digest,
    }

    report: dict[str, object] = {
        "retained_clusters": int(retained.value),
        "complete_clusters": int(complete.value),
        "mean_cluster_coverage": coverage.value,
        "eligible_comparisons": len(comparisons),
        "cluster_restart_counts": counts.tolist(),
        "iterations": fit.iterations,
        "results": results,
    }

    if not comparisons:
        report["mean_separation"] = None
        report["positive_separation_rate"] = None
        return None, report

    gaps = tuple(row.gap for row in comparisons)

    summary = context.evaluate(
        preprocessing_cosine_summary,
        consistencies,
        gaps,
    )

    mean_separation = summary["mean_separation"]
    mean_consistency = summary["mean_consistency"]
    original_favored = summary["original_favored"]
    swap_favored = summary["swap_favored"]
    ties = summary["ties"]

    if (
        mean_separation is None
        or mean_consistency is None
        or original_favored is None
        or swap_favored is None
        or ties is None
    ):
        raise ValueError("Incomplete cosine summary")

    if any(
        v < 0 or v != int(v) for v in (original_favored, swap_favored, ties)
    ) or original_favored + swap_favored + ties != len(gaps):
        raise ValueError("Invalid comparison classifications")

    positive_rate = context.evaluate(
        positive_separation_rate,
        int(original_favored),
        len(gaps),
        require_certified=True,
    )

    separation = mean(gaps)

    report.update(
        {
            "mean_separation": mean_separation,
            "mean_consistency": mean_consistency,
            "positive_separation_rate": positive_rate.value,
            "original_favored": int(original_favored),
            "swap_favored": int(swap_favored),
            "ties": int(ties),
            "separation_evidence": separation.evidence(),
            "comparisons": [
                {
                    "key": row.key,
                    "groups": row.groups,
                    "same": row.same.evidence(),
                    "swapped": row.swapped.evidence(),
                    "separation": row.gap.evidence(),
                    "sign": row.gap.sign(),
                }
                for row in comparisons
            ],
        }
    )

    results.update(
        {
            "summary": summary.ref.digest,
            "positive_rate": positive_rate.ref.digest,
        }
    )

    return separation, report


@diagnostic(config=DiagnosticConfig)
def compare_preprocessing(
    context: StageContext[DiagnosticConfig],
) -> None:
    """Compare the paired preprocessing conditions."""

    shifted = read_candidates(context, "minimum_shift")
    clipped = read_candidates(context, "preserve_intercept_clip")

    if (
        shifted.seed != clipped.seed
        or shifted.initial_rng_sha256 != clipped.initial_rng_sha256
        or not np.array_equal(shifted.cell_ids, clipped.cell_ids)
        or not np.array_equal(shifted.gene_ids, clipped.gene_ids)
    ):
        raise ValueError("Experimental arms differ")

    baseline, baseline_report = measure_arm(context, shifted)

    treatment, treatment_report = measure_arm(context, clipped)

    report: dict[str, object] = {
        "seed": shifted.seed,
        "minimum_shift": baseline_report,
        "preserve_intercept_clip": treatment_report,
        "separation_improvement": None,
    }

    if baseline is not None and treatment is not None:
        improvement = context.evaluate(
            separation_improvement,
            (baseline.lower, baseline.upper),
            (treatment.lower, treatment.upper),
        )

        report.update(
            {
                "separation_improvement": improvement.value,
                "improvement_result": improvement.ref.digest,
                "improvement_evidence": (treatment - baseline).evidence(),
            }
        )

    context.outputs["stability"].write_text(json.dumps(report, indent=2))
