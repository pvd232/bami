"""Compare nuisance-correction transformations using paired NMF restarts."""

import json
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
from typing import Literal

import numpy as np
import torch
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
from bami.diagnostics.restart_panel import enumerate_entries
from bami.diagnostics.restart_similarity import (
    Interval,
    group_similarity,
    mean,
    restart_summary,
)
from bami.proofs import PopulationRate, RestartCoverage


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


@observation
def matched_restart_cosine(
    left: np.ndarray,
    right: np.ndarray,
) -> float:
    """Measure optimal program agreement between two restarts.

    Let H^(r), H^(s) ∈ R_+^(K × p) denote two restart matrices.

    S_ij = cos(H^(r)_i, H^(s)_j)

    M_rs = (1/K) max_{π ∈ S_K} sum_{i=1}^K S_{i,π(i)}

    Each candidate program is matched to exactly one program
    from the other restart.
    """
    left = left.astype(np.float64)
    right = right.astype(np.float64)

    # Normalize explicitly to evaluate true cosine similarity.
    left /= np.linalg.norm(left, axis=1, keepdims=True)
    right /= np.linalg.norm(right, axis=1, keepdims=True)

    similarity = np.clip(left @ right.T, -1.0, 1.0)

    # Find the maximum-weight one-to-one assignment.
    rows, columns = linear_sum_assignment(
        similarity,
        maximize=True,
    )

    return float(similarity[rows, columns].mean())


@metric(specification=PopulationRate.rate)
def mean_matching_cosine(
    kept: Fraction,
    total: Fraction,
) -> Fraction:
    """Average matching cosine across all distinct restart pairs.

    M = (1 / binom(R, 2)) * sum_{r<s} M_rs

    kept = sum of recorded restart-pair scores.
    total = R(R-1)/2.
    """
    return kept / total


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


@metric(
    specification=RestartCoverage.remaining,
    requires={
        "total": (mean_matching_cosine, "value"),
        "excluded": (mean_matching_cosine, "value"),
    },
)
def stability_improvement(
    total: Fraction,
    excluded: Fraction,
) -> Fraction:
    """Measure the signed change in matching stability.

    Delta = M_clip - M_shift

    Positive values favor intercept-preserving clipping.
    Negative values favor minimum-shifting.
    """
    return total - excluded

def arm_cosine_scores(fit):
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

    H = fit["programs"]
    A = fit["assignments"]

    if H.shape != (12, 30, 2000) or A.shape != (12, 30):
        raise ValueError("Unexpected candidate dimensions")

    R, K, p = H.shape

    if H.dtype.str != "<f4":
        raise ValueError("Expected little-endian binary32 programs")

    if A.dtype.kind not in "iu" or A.min() < 0 or A.max() >= K:
        raise ValueError("Invalid cluster assignments")

    # 1. Count distinct restarts contributing to each cluster.
    counts = (A[:, :, None] == np.arange(K)).any(axis=1).sum(axis=0)

    # Retain clusters represented in at least 70% of restarts.
    retained = np.flatnonzero(10 * counts >= 7 * R)

    # 2. Reuse BAMI's existing exact true cosine calculator.
    group = group_similarity(row.tobytes() for row in H.reshape(R * K, p))

    # 3. Measure consistency within each retained cluster.
    consistencies = []

    for c in retained:
        groups = [
            tuple(int(r * K + k) for k in np.flatnonzero(A[r] == c)) for r in range(R)
        ]

        present = [g for g in groups if g]

        consistency = mean(
            group(left, right) for left, right in combinations(present, 2)
        )

        consistencies.append((int(c), consistency))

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
    comparisons = []

    for key, groups in entries:
        a_r, b_r, a_s, b_s = groups

        aa = group(a_r, a_s)
        bb = group(b_r, b_s)
        ab = group(a_r, b_s)
        ba = group(b_r, a_s)

        same = mean((aa, bb))
        swapped = mean((ab, ba))
        separation = same - swapped

        comparisons.append((key, groups, same, swapped, separation))

    return counts, consistencies, comparisons
@diagnostic(config=DiagnosticConfig)
def compare_preprocessing(
    context: StageContext[DiagnosticConfig],
) -> None:
    """Compare stability using the same data and initial generator state."""

    shifted = read_candidates(context, "minimum_shift")
    clipped = read_candidates(context, "preserve_intercept_clip")

    # 1. Verify the paired experimental conditions.
    for key in (
        "cell_ids",
        "gene_ids",
        "seed",
        "initial_rng_sha256",
    ):
        if not np.array_equal(shifted[key], clipped[key]):
            raise ValueError(f"Experimental arms differ in {key}")

    # 2. Evaluate each arm independently through VIPER.
    baseline, baseline_report = measure_arm(context, shifted)

    treatment, treatment_report = measure_arm(context, clipped)

    # 3. Reference the exact original metric results for the comparison.
    improvement = context.evaluate(
        stability_improvement,
        treatment,
        baseline,
        require_certified=True,
    )

    # 4. Persist the paired comparison and its metric identities.
    report = {
        "seed": int(shifted["seed"]),
        "minimum_shift": baseline_report,
        "preserve_intercept_clip": treatment_report,
        "stability_improvement": improvement.value,
        "improvement_result": improvement.ref.digest,
    }

    context.outputs["stability"].write_text(json.dumps(report, indent=2))
