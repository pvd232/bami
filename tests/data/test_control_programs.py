"""Check NMF update equations, stopping, failure tracking, and consensus axes."""

import numpy as np
import pytest
import torch
from pydantic import ValidationError

from bami.data import control_programs as controls


@pytest.fixture
def values() -> torch.Tensor:
    """Provide a positive cell-by-gene matrix with variation along both axes."""
    return torch.tensor(
        [[0.3, 1.2, 0.7], [1.1, 0.2, 0.4], [0.5, 0.8, 1.3], [0.9, 0.6, 0.1]],
        dtype=torch.float32,
    )


def _direct_updates(
    values: torch.Tensor,
    programs: torch.Tensor,
    weights: torch.Tensor,
    config: controls.ControlProgramFitConfig,
    *,
    joint: bool,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Calculate each restart through explicit reconstructed matrices in float64."""
    observed = values.double()
    expected_programs = programs.double().clone()
    expected_weights = weights.double().clone()
    for _ in range(config.max_iterations):
        for restart in range(expected_programs.shape[0]):
            gene_weights = expected_programs[restart]
            cell_weights = expected_weights[restart]
            if joint:
                reconstructed = cell_weights @ gene_weights
                denominator = cell_weights.T @ reconstructed
                denominator += config.program_regularization * config.l1_ratio
                denominator += (
                    config.program_regularization
                    * (1.0 - config.l1_ratio)
                    * gene_weights
                )
                gene_weights *= (cell_weights.T @ observed) / (
                    denominator + config.epsilon
                )
            reconstructed = cell_weights @ gene_weights
            denominator = reconstructed @ gene_weights.T
            if joint:
                denominator += config.cell_weight_regularization * config.l1_ratio
                denominator += (
                    config.cell_weight_regularization
                    * (1.0 - config.l1_ratio)
                    * cell_weights
                )
            cell_weights *= (observed @ gene_weights.T) / (denominator + config.epsilon)
            if joint:
                gene_weights.clamp_(config.epsilon, config.max_factor_value)
            cell_weights.clamp_(config.epsilon, config.max_factor_value)
    return expected_programs, expected_weights


@pytest.mark.parametrize(
    "device", ["cpu", "cuda"] if torch.cuda.is_available() else ["cpu"]
)
@pytest.mark.parametrize("joint", [True, False])
def test_shared_updates_match_direct_reconstruction(
    values: torch.Tensor, device: str, joint: bool
) -> None:
    """Match several joint or fixed updates against an independent reconstruction."""
    values = values.to(device)
    config = controls.ControlProgramFitConfig(
        n_programs=2,
        n_restarts=2,
        max_iterations=4,
        check_every=3,
        target_mean_rmse=1.0e-12,
        initialization_scale=0.2,
        epsilon=1.0e-6,
        max_factor_value=1.4,
        program_regularization=0.07,
        cell_weight_regularization=0.05,
        l1_ratio=0.3,
        compile_updates=False,
    )
    torch.manual_seed(37)
    if joint:
        initial_weights = torch.randn(2, 4, 2, device=device).abs() * 0.2
        initial_programs = torch.randn(2, 2, 3, device=device).abs() * 0.2
        fixed_programs = None
    else:
        fixed_programs = torch.tensor([[0.7, 0.0, 0.4], [0.1, 0.8, 0.2]], device=device)
        initial_programs = fixed_programs.unsqueeze(0)
        initial_weights = torch.full(
            (1, 4, 2), config.refit_initial_weight, device=device
        )
    expected_programs, expected_weights = _direct_updates(
        values, initial_programs, initial_weights, config, joint=joint
    )
    torch.manual_seed(37)
    actual_programs, actual_weights, completed = controls._run_nmf_updates(
        values, config, fixed_programs=fixed_programs
    )
    assert completed == config.max_iterations
    torch.testing.assert_close(
        actual_programs.double(), expected_programs, rtol=2.0e-5, atol=2.0e-7
    )
    torch.testing.assert_close(
        actual_weights.double(), expected_weights, rtol=2.0e-5, atol=2.0e-7
    )
    if fixed_programs is not None:
        torch.testing.assert_close(
            actual_programs, initial_programs, rtol=0.0, atol=0.0
        )


@pytest.mark.parametrize("joint, expected_iterations", [(True, 2), (False, 5)])
def test_joint_stopping_and_fixed_update_budget(
    values: torch.Tensor, joint: bool, expected_iterations: int
) -> None:
    """Apply scheduled early stopping to joint fitting and the full fixed-fit budget."""
    config = controls.ControlProgramFitConfig(
        n_programs=2,
        n_restarts=2,
        max_iterations=5,
        check_every=2,
        target_mean_rmse=10.0,
        compile_updates=False,
    )
    fixed_programs = None if joint else values[:2].clone()
    torch.manual_seed(11)
    _, _, completed = controls._run_nmf_updates(
        values, config, fixed_programs=fixed_programs
    )
    assert completed == expected_iterations


@pytest.mark.parametrize(
    "joint, iterations, check_every, expected_calls",
    [(True, 5, 3, 3), (False, 2, 10, 2)],
)
def test_invalid_update_survives_clipping_until_check(
    values: torch.Tensor,
    monkeypatch: pytest.MonkeyPatch,
    joint: bool,
    iterations: int,
    check_every: int,
    expected_calls: int,
) -> None:
    """Remember a transient infinity through clipping and scheduled or final checks."""
    original_update = controls._update_cell_program_weights_from_products
    calls = 0

    def inject_infinity(
        cell_program_weights: torch.Tensor,
        numerator: torch.Tensor,
        program_gram: torch.Tensor,
        epsilon: float,
        l1_penalty: float,
        l2_penalty: float,
    ) -> torch.Tensor:
        """Introduce one arithmetic failure that the following clamp can conceal."""
        nonlocal calls
        calls += 1
        result = original_update(
            cell_program_weights,
            numerator,
            program_gram,
            epsilon,
            l1_penalty,
            l2_penalty,
        )
        if calls == 1:
            result[0, 0, 0] = float("inf")
        return result

    monkeypatch.setattr(
        controls, "_update_cell_program_weights_from_products", inject_infinity
    )
    config = controls.ControlProgramFitConfig(
        n_programs=2,
        n_restarts=2,
        max_iterations=iterations,
        check_every=check_every,
        target_mean_rmse=1.0e-12,
        max_factor_value=2.0,
        compile_updates=False,
    )
    fixed_programs = None if joint else values[:2].clone()
    with pytest.raises(FloatingPointError):
        controls._run_nmf_updates(values, config, fixed_programs=fixed_programs)
    assert calls == expected_calls


def test_consensus_counts_restarts_and_preserves_program_axes() -> None:
    """Count duplicate candidates once per restart and retain the correct gene rows."""
    gene_axes = np.array([[0, 0, 0], [0, 1, 2], [1, 1, 2], [1, 1, 2]])
    normalized = np.eye(3, dtype=np.float32)[gene_axes]
    scales = np.arange(1, 13, dtype=np.float32).reshape(4, 3, 1)
    programs = torch.from_numpy(normalized * scales)
    config = controls.ControlProgramFitConfig(
        n_restarts=4,
        n_programs=3,
        minimum_restart_coverage=0.75,
        consensus_initializations=1,
        consensus_max_iterations=20,
    )
    result = controls.build_control_program_consensus(programs, config, seed=19)
    np.testing.assert_allclose(result.normalized_restart_programs, normalized)
    cluster_ids = result.cluster_assignments[1]
    np.testing.assert_array_equal(result.cluster_assignments, cluster_ids[gene_axes])
    np.testing.assert_allclose(result.restart_coverage[cluster_ids], [0.5, 0.75, 0.75])
    assert set(result.retained_cluster_ids) == set(cluster_ids[1:])
    for row, cluster_id in zip(
        result.programs, result.retained_cluster_ids, strict=True
    ):
        gene = int(np.flatnonzero(cluster_ids == cluster_id)[0])
        np.testing.assert_allclose(row, np.eye(3)[gene], rtol=0.0, atol=1.0e-6)


@pytest.mark.parametrize(
    "field, value", [("epsilon", 1.0e-50), ("max_factor_value", 1.0e40)]
)
def test_config_rejects_unrepresentable_float32_controls(
    field: str, value: float
) -> None:
    """Reject positive controls that become zero or infinity in float32 arithmetic."""
    with pytest.raises(ValidationError):
        controls.ControlProgramFitConfig.model_validate({field: value})


def test_fit_boundary_requires_cuda(values: torch.Tensor) -> None:
    """Reject CPU inputs at the full fitting boundary before numerical work."""
    nuisance_variables = torch.zeros((values.shape[0], 2), dtype=torch.float32)
    config = controls.ControlProgramFitConfig(compile_updates=False)
    with pytest.raises(ValueError, match="GPU"):
        controls._fit_control_programs(values, nuisance_variables, config, seed=9)


def test_final_refit_reports_direct_error_per_cell(values: torch.Tensor) -> None:
    """Report one accurate reconstruction error for every cell after refitting."""
    programs = np.array([[0.7, 0.0, 0.4], [0.1, 0.8, 0.2]], dtype=np.float32)
    config = controls.ControlProgramFitConfig(
        max_iterations=4,
        check_every=3,
        epsilon=1.0e-6,
        max_factor_value=1.4,
        compile_updates=False,
    )
    weights, cell_rmse = controls._refit_cell_program_weights(values, programs, config)
    residuals = values.double() - weights.double() @ torch.from_numpy(programs).double()
    expected_rmse = residuals.square().mean(dim=1).sqrt()
    assert weights.shape == (values.shape[0], programs.shape[0])
    assert cell_rmse.shape == (values.shape[0],)
    assert cell_rmse.dtype == torch.float64
    torch.testing.assert_close(cell_rmse, expected_rmse, rtol=1.0e-5, atol=1.0e-7)
