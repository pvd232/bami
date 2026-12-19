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


def read_candidates(context, name):
    """Read a saved candidate tensor with its original identities."""
    with (
        context.input_file(name).open() as stream,
        np.load(stream, allow_pickle=False) as archive,
    ):
        return {key: archive[key] for key in archive.files}


@observation
def preprocessing_cosine_summary(
    consistencies: tuple,
    gaps: tuple,
) -> dict[str, float]:
    """Summarize within-cluster consistency and true cosine separation.

    Let T denote the eligible comparison inventory:

        T = {(a,b,r,s) : a < b, r < s,
             a and b appear in both r and s}

    Primary endpoint:

        mean_separation =
            (1 / |T|) * sum_{t∈T} Delta_t

    Secondary consistency endpoint:

        mean_consistency =
            (1 / K_retained) * sum_c consistency_c

    Comparison classifications:

        original_favored = sum_{t∈T} 1[Delta_t > 0]
        swap_favored     = sum_{t∈T} 1[Delta_t < 0]
        ties             = sum_{t∈T} 1[Delta_t = 0]

    Reuse the original BAMI implementation, classifying signs
    before rounding and rounding each final mean once.
    """

    return restart_summary(consistencies, gaps)


@metric(specification=PopulationRate.rate)
def positive_separation_rate(
    kept: Fraction,
    total: Fraction,
) -> Fraction:
    """Measure the fraction of comparisons favoring the original assignment.

    Rate = sum_{t∈T} 1[Delta_t > 0] / |T|
         = kept / total
    """
    return kept / total


@metric(specification=RestartCoverage.remaining)
def retained_cluster_count(
    total: Fraction,
    excluded: Fraction,
) -> Fraction:
    """Count clusters represented in at least 70% of restarts.

    d_c = sum_{r=1}^R 1[G_cr is nonempty]

    K_retained = sum_c 1[d_c / R >= 0.7]
               = total - excluded
    """
    return total - excluded


@metric(specification=RestartCoverage.remaining)
def complete_cluster_count(
    total: Fraction,
    excluded: Fraction,
) -> Fraction:
    """Count clusters represented in every restart.

    K_complete = sum_c 1[d_c = R]
               = total - excluded
    """
    return total - excluded


@metric(specification=RestartCoverage.mean)
def mean_cluster_coverage(
    observed: Fraction,
    programs: Fraction,
    restarts: Fraction,
) -> Fraction:
    """Average restart coverage across all candidate clusters.

    Coverage = (1 / (K * R)) * sum_c d_c
    """
    return observed / (programs * restarts)


@observation
def separation_improvement(
    baseline: Interval,
    treatment: Interval,
) -> float:
    """Measure the change in mean true cosine separation.

    Improvement = mean_separation_clip - mean_separation_shift

    Subtract the unrounded rational enclosures before rounding
    the final difference to binary64.
    """
    return float(reference.decoded((treatment - baseline).word()))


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
