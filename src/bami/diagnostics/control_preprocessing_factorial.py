"""Factorial ablation of intercept treatment and nonnegativity correction."""

import json
from fractions import Fraction
from hashlib import sha256
from typing import Literal

import numpy as np
import torch
from viper.config import DiagnosticConfig
from viper.metrics import observation
from viper.stages import StageContext, build, diagnostic

from bami.data.control_programs import (
    ControlProgramFitConfig,
    _fit_nmf_restarts,
    _regress_control_expression,
    _shift_residuals_for_nmf,
    build_control_program_consensus,
)
from bami.diagnostics import portable_reference as reference
from bami.diagnostics.control_preprocessing import (
    CandidateFit,
    measure_arm,
    read_candidates,
)
from bami.diagnostics.restart_similarity import Interval, mean

type InterceptTreatment = Literal["remove", "preserve"]
type NonnegativeTransform = Literal["minimum_shift", "clip"]

CONDITIONS: tuple[tuple[InterceptTreatment, NonnegativeTransform], ...] = (
    ("remove", "minimum_shift"),
    ("preserve", "minimum_shift"),
    ("remove", "clip"),
    ("preserve", "clip"),
)


class FactorialFitConfig(ControlProgramFitConfig):
    """Choose intercept treatment and nonnegativity correction independently."""

    intercept: InterceptTreatment
    nonnegative: NonnegativeTransform


def condition_name(
    intercept: InterceptTreatment,
    nonnegative: NonnegativeTransform,
) -> str:
    """Identify one condition by both independently varied factors."""
    return f"{intercept}_intercept_{nonnegative}"


@build(config=FactorialFitConfig)
def fit_factorial_arm(
    context: StageContext[FactorialFitConfig],
) -> None:
    """Fit candidates under one cell of the 2 × 2 preprocessing design."""

    # 1. Recover the same control cells and gene panel for all four arms.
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

    # 2. Fit the identical nuisance regression in all four arms.
    C = torch.from_numpy(expression).to("cuda")
    Q = torch.from_numpy(nuisance).to("cuda")

    residuals, coefficients = _regress_control_expression(C, Q)

    # 3. Change only the preprocessing transformation.
    if context.config.intercept == "remove":
        adjusted = residuals
    else:
        # Preserve the fitted intercept while subtracting nuisance effects.
        adjusted = C - Q @ coefficients[1:]

    if context.config.nonnegative == "minimum_shift":
        X, _ = _shift_residuals_for_nmf(adjusted)
    else:
        X = adjusted.clamp_min(0.0)

    del residuals, adjusted

    # 4. Reset the generator so all four arms receive identical initial factors.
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
def separation_contrast(
    baseline: tuple[Fraction, Fraction],
    treatment: tuple[Fraction, Fraction],
) -> float:
    """Contrast two exact mean-separation intervals.

    For baseline B = [b_l, b_u] and treatment T = [t_l, t_u],
    T - B = [t_l - b_u, t_u - b_l].

    Round once to binary64 after forming the contrast. For the interaction,
    B and T are the intercept effects under minimum shifting and clipping.
    """
    return float(reference.decoded((Interval(*treatment) - Interval(*baseline)).word()))


@diagnostic(config=DiagnosticConfig)
def compare_factorial_preprocessing(
    context: StageContext[DiagnosticConfig],
) -> None:
    """Measure the four arms and their factorial separation contrasts.

    Let a, b, c, d be mean separations for (remove, shift),
    (preserve, shift), (remove, clip), (preserve, clip), respectively.

    Intercept main effect = ((b - a) + (d - c)) / 2.
    Clip main effect = ((c - a) + (d - b)) / 2.
    Interaction = (d - c) - (b - a).
    """
    names = tuple(condition_name(i, t) for i, t in CONDITIONS)
    fits: dict[str, CandidateFit] = {
        name: read_candidates(context, name) for name in names
    }
    baseline = fits[names[0]]

    for name, fit in fits.items():
        if (
            fit.seed != baseline.seed
            or fit.initial_rng_sha256 != baseline.initial_rng_sha256
            or not np.array_equal(fit.cell_ids, baseline.cell_ids)
            or not np.array_equal(fit.gene_ids, baseline.gene_ids)
        ):
            raise ValueError(f"Experimental identities differ: {name}")

    separations: list[Interval | None] = []
    arms: dict[str, dict[str, object]] = {}

    for name, fit in fits.items():
        separation, arm = measure_arm(context, fit)
        separations.append(separation)
        arms[name] = arm

    a, b, c, d = separations
    effects: dict[str, object] = {}

    def measure_contrast(
        name: str,
        left: Interval | None,
        right: Interval | None,
    ) -> None:
        if left is None or right is None:
            effects[name] = None
            return
        result = context.evaluate(
            separation_contrast,
            (left.lower, left.upper),
            (right.lower, right.upper),
        )
        effects[name] = {
            "value": result.value,
            "result": result.ref.digest,
            "evidence": (right - left).evidence(),
        }

    # Four simple effects.
    measure_contrast("intercept_effect_under_shift", a, b)
    measure_contrast("intercept_effect_under_clip", c, d)
    measure_contrast("clip_effect_with_intercept_removed", a, c)
    measure_contrast("clip_effect_with_intercept_preserved", b, d)

    # Average main effects and difference-in-differences.
    if a is not None and b is not None and c is not None and d is not None:
        measure_contrast("mean_intercept_effect", mean((a, c)), mean((b, d)))
        measure_contrast("mean_clip_effect", mean((a, b)), mean((c, d)))
        measure_contrast("interaction", b - a, d - c)
    else:
        effects.update(
            mean_intercept_effect=None,
            mean_clip_effect=None,
            interaction=None,
        )

    report: dict[str, object] = {
        "seed": baseline.seed,
        "initial_rng_sha256": baseline.initial_rng_sha256,
        "arms": arms,
        "effects": effects,
    }
    context.outputs["stability"].write_text(json.dumps(report, indent=2))
