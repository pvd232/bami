"""Compare nuisance-correction transformations using paired NMF restarts."""

import json
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
from typing import Literal

import numpy as np
import torch
from scipy.optimize import linear_sum_assignment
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
