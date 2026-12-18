"""Prepare control expression and learn recurring gene programs.

Extract aligned control cells and selected genes, adjust their expression for
cell measurements, fit programs on CUDA, and retain patterns across restarts.
"""

from dataclasses import dataclass

import numpy as np
import torch
from numpy.typing import NDArray
from pydantic import Field, TypeAdapter, model_validator
from sklearn.cluster import KMeans
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.atlas import control_mask
from bami.data.fast_h5ad import FastH5ADLoader
from bami.data.gene_panels import GenePanel


def _read_control_expression(
    slim_atlas: FastH5ADLoader,
    gene_columns: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Read control cells at the selected columns of the normalized atlas.

    Rows follow the control cells in slim_atlas; columns follow gene_columns.
    The returned values retain the normalization already stored in slim_atlas.

    Returns
    -------
    expression : np.ndarray, shape (n_controls, n_genes)
        Normalized expression for each selected cell and gene.
    cell_ids : np.ndarray, shape (n_controls,)
        Cell identifiers in the same order as the expression rows.
    gene_ids : np.ndarray, shape (n_genes,)
        Gene identifiers in the same order as the expression columns.
    """
    # 1. Select controls among the cells already retained by QC.
    control_rows = np.flatnonzero(control_mask(slim_atlas)).astype(np.int32)

    # 2. Extract existing normalized values for these cells and selected genes.
    # The requested column order preserves the order saved by gene selection.
    expression = slim_atlas.read_X_rows_cols(row_idx=control_rows, col_idx=gene_columns)

    # 3. Keep IDs aligned so expression[i, j] belongs to cell_ids[i], gene_ids[j].
    cell_ids = slim_atlas.obs_names[control_rows]
    gene_ids = slim_atlas.var_names[gene_columns]

    return expression, cell_ids, gene_ids


@build(config=BuildConfig)
def prepare_control_expression(
    context: StageContext[BuildConfig],
) -> None:
    """Save a reusable subset of the normalized atlas for control-state fitting.

    control_panel supplies the selected genes' atlas columns. slim_atlas
    supplies the normalized values for the cells retained by QC.

    Write control_expression.npz with three separate arrays: expression
    (n_controls, n_genes), cell_ids (n_controls,), and gene_ids (n_genes,).
    The ID arrays label the matrix's rows and columns, respectively.
    """

    # 1. Read the atlas column numbers saved by select_control_genes.
    # Normalization retained the full gene axis, so these columns still apply.
    panel = TypeAdapter(GenePanel).validate_json(
        context.input_file("control_panel").read_text()
    )
    gene_cols = np.asarray(panel["gene_columns"], dtype=np.int32)

    # 2. Read the existing normalized values for controls at those gene columns.
    with (
        context.input_file("slim_atlas").open() as stream,
        FastH5ADLoader(stream) as slim_atlas,
    ):
        expression, cell_ids, gene_ids = _read_control_expression(slim_atlas, gene_cols)

    # 3. Save the smaller matrix so repeated fits can reuse the same control data.
    # Store its row and column labels alongside the values under separate keys.
    np.savez(
        context.outputs["control_expression"],
        expression=expression,
        cell_ids=cell_ids,
        gene_ids=gene_ids,
    )


@torch.no_grad()
def _regress_control_expression(
    expression: torch.Tensor,
    cell_nuisance_var: torch.Tensor,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Subtract expression predicted from the selected cell measurements.

    Validated inputs have shapes (cells, genes) and (cells, measurements).
    Return residuals and (measurements + 1, genes) coefficients on the input
    device. Coefficient row zero is the intercept.
    """
    # 1. The leading column of ones gives each gene its own intercept.
    design = torch.ones(
        expression.shape[0],
        cell_nuisance_var.shape[1] + 1,
        dtype=expression.dtype,
        device=expression.device,
    )
    design[:, 1:] = cell_nuisance_var

    # 2. Solve through the small measurement-by-measurement Gram matrix.
    # Preserve the existing pseudoinverse tolerance formula explicitly.
    gram = design.T @ design
    cross_products = design.T @ expression
    relative_tolerance = max(gram.shape) * torch.finfo(gram.dtype).eps
    coefficients = (
        torch.linalg.pinv(gram, atol=0.0, rtol=relative_tolerance, hermitian=False)
        @ cross_products
    )

    # 3. Save the coefficients so this subtraction can be reversed.
    return expression - design @ coefficients, coefficients


@torch.no_grad()
def _shift_residuals_for_nmf(
    residual_expression: torch.Tensor,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Return nonnegative (cells, genes) values and (genes,) added offsets."""
    # 1. Bring each negative gene minimum to zero.
    gene_offsets = (-residual_expression.amin(dim=0)).clamp_min(0.0)
    # 2. Apply each gene's constant across every cell.
    return residual_expression + gene_offsets, gene_offsets


def _update_programs(
    programs: torch.Tensor,
    cell_program_weights: torch.Tensor,
    values: torch.Tensor,
    epsilon: float,
    l1_penalty: float,
    l2_penalty: float,
) -> torch.Tensor:
    """Update H in X ~ W @ H for every restart.

    X: (cells, genes); W: (restarts, cells, programs);
    H: (restarts, programs, genes). Inputs are nonnegative on one device.
    """
    # 1. Sum expression across cells, weighted by each cell's program activity.
    transposed_weights = cell_program_weights.transpose(1, 2)
    numerator = transposed_weights @ values.unsqueeze(0)

    # 2. (W.T @ W) @ H uses a small program-by-program intermediate.
    # This order avoids a full reconstruction per restart.
    weight_gram = transposed_weights @ cell_program_weights
    denominator = weight_gram @ programs

    # 3. L1 adds a constant penalty; L2 scales with the current gene weight.
    denominator = denominator + l1_penalty + l2_penalty * programs + epsilon
    return programs * (numerator / denominator)


def _update_cell_program_weights_from_products(
    cell_program_weights: torch.Tensor,
    numerator: torch.Tensor,
    program_gram: torch.Tensor,
    epsilon: float,
    l1_penalty: float,
    l2_penalty: float,
) -> torch.Tensor:
    """Update W using X @ H.T and H @ H.T already calculated by the caller.

    W and numerator: (restarts, cells, programs);
    program_gram: (restarts, programs, programs).
    """
    # 1. W @ (H @ H.T) gives the reconstructed weighted sums.
    denominator = cell_program_weights @ program_gram
    denominator = denominator + l1_penalty + l2_penalty * cell_program_weights + epsilon
    # 2. Their ratio increases or decreases each cell's program weight.
    return cell_program_weights * (numerator / denominator)


def _update_cell_program_weights(
    cell_program_weights: torch.Tensor,
    programs: torch.Tensor,
    values: torch.Tensor,
    epsilon: float,
    l1_penalty: float,
    l2_penalty: float,
) -> torch.Tensor:
    """Update W after H changes, sharing X across all restarts."""
    transposed_programs = programs.transpose(1, 2)
    numerator = values.unsqueeze(0) @ transposed_programs
    program_gram = programs @ transposed_programs
    return _update_cell_program_weights_from_products(
        cell_program_weights, numerator, program_gram, epsilon, l1_penalty, l2_penalty
    )


class ControlProgramFitConfig(BuildConfig):
    """Control joint NMF fitting, consensus selection, and the final refit."""

    n_programs: int = Field(
        default=30, gt=0, description="Gene programs fitted in each NMF restart."
    )
    n_restarts: int = Field(
        default=12, gt=1, description="Independent initializations fitted together."
    )
    max_iterations: int = Field(
        default=500,
        gt=0,
        description="Maximum joint updates and full fixed-program refit budget.",
    )
    program_regularization: float = Field(
        default=10.0,
        ge=0.0,
        allow_inf_nan=False,
        description="Penalty strength for program gene weights during joint fitting.",
    )
    cell_weight_regularization: float = Field(
        default=0.0,
        ge=0.0,
        allow_inf_nan=False,
        description="Penalty strength for cell weights during joint fitting.",
    )
    l1_ratio: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        allow_inf_nan=False,
        description="Fraction of each penalty assigned to L1; the remainder uses L2.",
    )
    compile_updates: bool = Field(
        default=True, description="Enable Torch compilation of repeated update kernels."
    )
    initialization_scale: float = Field(
        default=0.1,
        gt=0.0,
        allow_inf_nan=False,
        description="Multiplier applied to absolute normal initial draws.",
    )
    epsilon: float = Field(
        default=1.0e-9,
        gt=0.0,
        allow_inf_nan=False,
        description="Denominator stabilizer and minimum learned weight.",
    )
    max_factor_value: float = Field(
        default=1.0e4,
        gt=0.0,
        allow_inf_nan=False,
        description="Maximum learned gene or cell weight.",
    )
    check_every: int = Field(
        default=10, gt=0, description="Updates between numerical and stopping checks."
    )
    target_mean_rmse: float = Field(
        default=1.0e-4,
        gt=0.0,
        allow_inf_nan=False,
        description="Joint fitting stops below this verified mean restart RMSE.",
    )
    consensus_initializations: int = Field(
        default=10, gt=0, description="KMeans initializations on candidate programs."
    )
    consensus_max_iterations: int = Field(
        default=300, gt=0, description="Maximum KMeans iterations per initialization."
    )
    consensus_tolerance: float = Field(
        default=1.0e-4,
        ge=0.0,
        allow_inf_nan=False,
        description="KMeans tolerance for changes in cluster centers.",
    )
    minimum_restart_coverage: float = Field(
        default=0.7,
        gt=0.0,
        le=1.0,
        allow_inf_nan=False,
        description="Minimum fraction of NMF restarts represented in a cluster.",
    )
    refit_initial_weight: float = Field(
        default=0.1,
        gt=0.0,
        allow_inf_nan=False,
        description="Constant starting cell weight during the fixed-program refit.",
    )

    @model_validator(mode="after")
    def validate_factor_bounds(self) -> ControlProgramFitConfig:
        """Require ordered bounds and usable float32 update constants."""
        if self.max_factor_value < self.epsilon:
            raise ValueError("max_factor_value must be at least epsilon")

        # Python floats can remain finite while their float32 values become
        # zero or infinity. Include the effective split penalties in this check.
        scalars = {
            "epsilon": self.epsilon,
            "max_factor_value": self.max_factor_value,
            "initialization_scale": self.initialization_scale,
            "refit_initial_weight": self.refit_initial_weight,
            "program_regularization": self.program_regularization,
            "cell_weight_regularization": self.cell_weight_regularization,
            "l1_ratio": self.l1_ratio,
            "program_l1_penalty": self.program_regularization * self.l1_ratio,
            "program_l2_penalty": self.program_regularization * (1.0 - self.l1_ratio),
            "cell_l1_penalty": self.cell_weight_regularization * self.l1_ratio,
            "cell_l2_penalty": self.cell_weight_regularization * (1.0 - self.l1_ratio),
        }
        with np.errstate(over="ignore", under="ignore"):
            for name, value in scalars.items():
                converted = np.float32(value)
                if not np.isfinite(converted) or (value > 0.0 and converted == 0.0):
                    raise ValueError(
                        f"{name} must remain finite and preserve positive values "
                        "when converted to float32"
                    )
        return self


@torch.no_grad()
def _estimate_nmf_rmse(
    values: torch.Tensor,
    cell_program_weights: torch.Tensor,
    programs: torch.Tensor,
    input_squared_norm: torch.Tensor,
) -> torch.Tensor:
    """Estimate each restart's RMSE through small Gram matrices.

    Matrix products use float32 and reductions use float64. Cancellation can
    affect small errors, so direct residuals verify every proposed early stop.
    """
    # 1. Expand ||X - W @ H||² into the input norm, cross term, and fitted norm.
    transposed_weights = cell_program_weights.transpose(1, 2)
    weighted_values = transposed_weights @ values.unsqueeze(0)
    cross_term = (weighted_values * programs).sum(dim=(1, 2), dtype=torch.float64)
    weight_gram = transposed_weights @ cell_program_weights
    program_gram = programs @ programs.transpose(1, 2)
    fitted_squared_norm = (weight_gram * program_gram).sum(
        dim=(1, 2), dtype=torch.float64
    )
    # 2. Each (restarts,) entry becomes an RMSE across all cells and genes.
    squared_error = (
        input_squared_norm - 2.0 * cross_term + fitted_squared_norm
    ).clamp_min(0.0)
    return (squared_error / values.numel()).sqrt()


@torch.no_grad()
def _measure_nmf_rmse(
    values: torch.Tensor,
    cell_program_weights: torch.Tensor,
    programs: torch.Tensor,
) -> torch.Tensor:
    """Measure (restarts,) float64 RMSE directly, one reconstruction at a time."""
    errors = torch.empty(programs.shape[0], dtype=torch.float64, device=values.device)
    # 1. Each residual has shape (cells, genes), limiting temporary storage.
    for restart in range(programs.shape[0]):
        residuals = torch.addmm(
            values,
            cell_program_weights[restart],
            programs[restart],
            beta=1.0,
            alpha=-1.0,
        )
        errors[restart] = (
            torch.linalg.vector_norm(residuals, dtype=torch.float64)
            / values.numel() ** 0.5
        )
    # 2. Invalid diagnostics fail before determining stopping or output.
    if torch.isfinite(errors).all().item() is False:
        raise FloatingPointError("NMF reconstruction error is nonfinite")
    return errors


@torch.no_grad()
def _initialize_nmf_factors(
    values: torch.Tensor,
    config: ControlProgramFitConfig,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Draw W first and H second from the existing Torch generator state."""
    cells, genes = values.shape
    cell_program_weights = (
        torch.randn(
            config.n_restarts,
            cells,
            config.n_programs,
            device=values.device,
            dtype=values.dtype,
        ).abs()
        * config.initialization_scale
    )
    programs = (
        torch.randn(
            config.n_restarts,
            config.n_programs,
            genes,
            device=values.device,
            dtype=values.dtype,
        ).abs()
        * config.initialization_scale
    )
    return programs, cell_program_weights


@torch.no_grad()
def _run_nmf_updates(
    values: torch.Tensor,
    config: ControlProgramFitConfig,
    *,
    fixed_programs: torch.Tensor | None = None,
) -> tuple[torch.Tensor, torch.Tensor, int]:
    """Run joint NMF updates or fit cell weights against fixed gene programs.

    values: (cells, genes), validated nonnegative values on one device.
    fixed_programs: optional (programs, genes) matrix on the same device.

    Return batched gene weights, batched cell weights, and completed updates.
    Joint fitting uses config.n_restarts batches; fixed fitting uses one.
    """
    # 1. Joint fitting draws independent factors. Fixed fitting keeps H exact
    # and caches X @ H.T and H @ H.T for the entire refit.
    fixed_products: tuple[torch.Tensor, torch.Tensor] | None = None
    input_squared_norm: torch.Tensor | None = None
    if fixed_programs is None:
        programs, cell_weights = _initialize_nmf_factors(values, config)
        input_squared_norm = torch.linalg.vector_norm(
            values, dtype=torch.float64
        ).square()
        update_cells = _update_cell_program_weights
        cell_l1 = config.cell_weight_regularization * config.l1_ratio
        cell_l2 = config.cell_weight_regularization * (1.0 - config.l1_ratio)
    else:
        programs = fixed_programs.unsqueeze(0)
        transposed_programs = programs.transpose(1, 2)
        numerator = values.unsqueeze(0) @ transposed_programs
        program_gram = programs @ transposed_programs
        if (
            torch.isfinite(numerator).all() & torch.isfinite(program_gram).all()
        ).item() is False:
            raise FloatingPointError("Fixed-program matrix products are nonfinite")
        fixed_products = (numerator, program_gram)
        cell_weights = torch.full_like(numerator, config.refit_initial_weight)
        update_cells = _update_cell_program_weights_from_products
        cell_l1 = cell_l2 = 0.0

    # 2. Prepare compiled wrappers once; each kernel compiles on its first call.
    update_programs = _update_programs
    if config.compile_updates:
        update_cells = torch.compile(update_cells)
        if fixed_products is None:
            update_programs = torch.compile(update_programs)
    program_l1 = config.program_regularization * config.l1_ratio
    program_l2 = config.program_regularization * (1.0 - config.l1_ratio)
    finite_updates = torch.ones((), dtype=torch.bool, device=values.device)
    completed_iterations = 0

    for iteration in range(config.max_iterations):
        # 3. Joint updates use the new H when updating W. Fixed updates reuse
        # both cached products and apply zero explicit penalties.
        if fixed_products is None:
            programs = update_programs(
                programs,
                cell_weights,
                values,
                config.epsilon,
                program_l1,
                program_l2,
            )
            cell_weights = update_cells(
                cell_weights,
                programs,
                values,
                config.epsilon,
                cell_l1,
                cell_l2,
            )
        else:
            numerator, program_gram = fixed_products
            cell_weights = update_cells(
                cell_weights,
                numerator,
                program_gram,
                config.epsilon,
                cell_l1,
                cell_l2,
            )

        # 4. Remember failed arithmetic before bounds can hide an infinity.
        # Bounds apply only to learned factors; fixed gene programs stay exact.
        finite_updates &= torch.isfinite(cell_weights).all()
        if fixed_products is None:
            finite_updates &= torch.isfinite(programs).all()
            programs.clamp_(min=config.epsilon, max=config.max_factor_value)
        cell_weights.clamp_(min=config.epsilon, max=config.max_factor_value)

        # 5. Synchronize at scheduled checks and the last update.
        completed_iterations = iteration + 1
        check_due = (
            completed_iterations % config.check_every == 0
            or completed_iterations == config.max_iterations
        )
        if check_due:
            if finite_updates.item() is False:
                raise FloatingPointError("NMF updates produced a nonfinite factor")

            # 6. Only joint fitting can stop early. A compact error estimate
            # screens candidates; direct residuals verify the strict threshold.
            if (
                input_squared_norm is not None
                and completed_iterations < config.max_iterations
            ):
                estimate = _estimate_nmf_rmse(
                    values, cell_weights, programs, input_squared_norm
                ).mean()
                confirm = ~torch.isfinite(estimate) | (
                    estimate < config.target_mean_rmse
                )
                if confirm.item():
                    measured = _measure_nmf_rmse(values, cell_weights, programs)
                    if measured.mean().item() < config.target_mean_rmse:
                        break

    return programs, cell_weights, completed_iterations


@torch.no_grad()
def _fit_nmf_restarts(
    values: torch.Tensor,
    config: ControlProgramFitConfig,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, int]:
    """Return joint factors, directly measured restart RMSE, and update count."""
    programs, cell_weights, iterations = _run_nmf_updates(values, config)
    rmse = _measure_nmf_rmse(values, cell_weights, programs)
    return programs, cell_weights, rmse, iterations


@torch.no_grad()
def _refit_cell_program_weights(
    values: torch.Tensor,
    programs: NDArray[np.float32],
    config: ControlProgramFitConfig,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Return (cells, programs) weights and (cells,) float64 RMSE on the GPU."""
    # 1. Upload the retained (programs, genes) matrix once, then fit W.
    program_tensor = torch.as_tensor(programs, dtype=values.dtype, device=values.device)
    _, batched_weights, _ = _run_nmf_updates(
        values, config, fixed_programs=program_tensor
    )
    cell_weights = batched_weights[0]

    # 2. Reduce direct reconstruction residuals across genes for each cell.
    residuals = torch.addmm(values, cell_weights, program_tensor, beta=1.0, alpha=-1.0)
    cell_rmse = torch.linalg.vector_norm(residuals, dim=1, dtype=torch.float64) / (
        values.shape[1] ** 0.5
    )
    if torch.isfinite(cell_rmse).all().item() is False:
        raise FloatingPointError("Cell reconstruction error is nonfinite")
    return cell_weights, cell_rmse


@dataclass(frozen=True)
class ControlProgramConsensus:
    """Keep retained program rows and the evidence for their selection.

    programs: (retained_programs, genes), selected fitted cluster centers.
    normalized_restart_programs: (restarts, programs_per_restart, genes).
    cluster_assignments: (restarts, programs_per_restart), cluster IDs.
    restart_coverage: (clusters,), fraction of contributing restarts.
    retained_cluster_ids: (retained_programs,), IDs in program-row order.

    Arrays reside on CPU and retain the original gene-column order.
    """

    programs: NDArray[np.float32]
    normalized_restart_programs: NDArray[np.float32]
    cluster_assignments: NDArray[np.int32]
    restart_coverage: NDArray[np.float32]
    retained_cluster_ids: NDArray[np.int32]

def build_control_program_consensus(
    programs: torch.Tensor,
    config: ControlProgramFitConfig,
    *,
    seed: int,
) -> ControlProgramConsensus:
    """Normalize freshly fitted NMF programs and construct their consensus."""

    # Normalize each candidate across its gene coordinates.
    # This removes differences in magnitude between fitted programs.
    program_array = programs.detach().cpu().numpy()
    lengths = np.linalg.norm(program_array, axis=2, keepdims=True)

    if np.any(~np.isfinite(lengths) | (lengths <= 0.0)):
        raise FloatingPointError("Program lengths must be finite and positive")

    normalized_programs = np.ascontiguousarray(
        program_array / lengths,
        dtype=np.float32,
    )

    return cluster_normalized_programs(
        normalized_programs,
        config,
        seed=seed,
    )


def cluster_normalized_programs(
    normalized_programs: NDArray[np.float32],
    config: ControlProgramFitConfig,
    *,
    seed: int,
) -> ControlProgramConsensus:
    """Construct consensus programs from normalized NMF candidates.

    Input axes identify restart, candidate program and gene.
    Coverage is calculated over the supplied restarts, allowing
    independent consensus recovery from subsets of an archived fit.
    """
    restarts, programs_per_restart, genes = normalized_programs.shape

    if restarts < 2 or programs_per_restart != config.n_programs or genes == 0:
        raise ValueError("Invalid candidate program dimensions")

    if normalized_programs.dtype != np.float32:
        raise ValueError("Expected float32 candidate programs")

    # 1. Pool candidates across the supplied restarts.
    # Row r*K + k identifies candidate k from restart r.
    candidates = normalized_programs.reshape(
        restarts * programs_per_restart,
        genes,
    )

    clustering = KMeans(
        n_clusters=config.n_programs,
        init="k-means++",
        n_init=config.consensus_initializations,
        max_iter=config.consensus_max_iterations,
        tol=config.consensus_tolerance,
        algorithm="lloyd",
        random_state=seed,
    ).fit(candidates)

    assignments = np.asarray(
        clustering.labels_,
        dtype=np.int32,
    ).reshape(restarts, programs_per_restart)

    centers = np.asarray(
        clustering.cluster_centers_,
        dtype=np.float32,
    )

    # 2. Each restart contributes at most one vote per cluster,
    # regardless of how many candidates receive the same assignment.
    coverage = np.zeros(config.n_programs, dtype=np.float32)

    for restart_assignments in assignments:
        coverage[np.unique(restart_assignments)] += 1.0

    coverage /= restarts

    retained_cluster_ids = np.flatnonzero(
        coverage >= config.minimum_restart_coverage
    ).astype(np.int32)

    if retained_cluster_ids.size == 0:
        raise ValueError("Restart coverage filtering retained zero programs")

    # 3. Preserve cluster-ID order and remove tiny negative roundoff
    # before these centers enter nonnegative cell-weight fitting.
    retained_programs = np.clip(
        centers[retained_cluster_ids],
        0.0,
        None,
    ).astype(np.float32, copy=False)

    return ControlProgramConsensus(
        programs=retained_programs,
        normalized_restart_programs=normalized_programs,
        cluster_assignments=assignments,
        restart_coverage=coverage,
        retained_cluster_ids=retained_cluster_ids,
    )
    
def build_control_program_consensus(
    programs: torch.Tensor,
    config: ControlProgramFitConfig,
    *,
    seed: int,
) -> ControlProgramConsensus:
    """Cluster normalized gene programs and filter by distinct restart coverage."""
    restarts, programs_per_restart, genes = programs.shape

    # 1. Move the small gene-program array to CPU and normalize each row.
    # Proportional vectors become identical, emphasizing relative gene weights.
    program_array = programs.detach().cpu().numpy()
    lengths = np.linalg.norm(program_array, axis=2, keepdims=True)
    if np.any(~np.isfinite(lengths) | (lengths <= 0.0)):
        raise FloatingPointError("Program lengths must be finite and positive")
    normalized_programs = np.ascontiguousarray(
        program_array / lengths, dtype=np.float32
    )

    # 2. Flatten restart/program axes for clustering. Row r*K + k retains
    # candidate k from restart r, so labels can recover their origin.
    candidates = normalized_programs.reshape(restarts * programs_per_restart, genes)
    clustering = KMeans(
        n_clusters=config.n_programs,
        init="k-means++",
        n_init=config.consensus_initializations,
        max_iter=config.consensus_max_iterations,
        tol=config.consensus_tolerance,
        algorithm="lloyd",
        random_state=seed,
    ).fit(candidates)
    assignments = np.asarray(clustering.labels_, dtype=np.int32).reshape(
        restarts, programs_per_restart
    )
    centers = np.asarray(clustering.cluster_centers_, dtype=np.float32)

    # 3. Give each restart one vote per represented cluster. At 12 restarts
    # and 0.7 coverage, a retained cluster needs 9 distinct contributing fits.
    coverage = np.zeros(config.n_programs, dtype=np.float32)
    for restart_assignments in assignments:
        coverage[np.unique(restart_assignments)] += 1.0
    coverage /= restarts
    retained_cluster_ids = np.flatnonzero(
        coverage >= config.minimum_restart_coverage
    ).astype(np.int32)
    if retained_cluster_ids.size == 0:
        raise ValueError("Restart coverage filtering retained zero programs")

    # 4. Preserve cluster-ID order and remove tiny negative roundoff before
    # these centers become fixed inputs to nonnegative cell-weight fitting.
    retained_programs = np.clip(centers[retained_cluster_ids], 0.0, None).astype(
        np.float32, copy=False
    )
    return ControlProgramConsensus(
        programs=retained_programs,
        normalized_restart_programs=normalized_programs,
        cluster_assignments=assignments,
        restart_coverage=coverage,
        retained_cluster_ids=retained_cluster_ids,
    )


@dataclass(frozen=True)
class ControlProgramFitResult:
    """Group CPU results while preserving cell and gene order.

    cell_program_weights: (cells, retained_programs).
    cell_reconstruction_rmse: (cells,), error across genes.
    regression_coefficients: (measurements + 1, genes), intercept first.
    gene_offsets: (genes,), constants added before NMF.
    restart_reconstruction_rmse: (restarts,), initial-fit errors.
    completed_nmf_iterations: initial alternating update pairs performed.

    Cell-weight columns follow consensus.retained_cluster_ids.
    """

    consensus: ControlProgramConsensus
    cell_program_weights: NDArray[np.float32]
    cell_reconstruction_rmse: NDArray[np.float64]
    regression_coefficients: NDArray[np.float32]
    gene_offsets: NDArray[np.float32]
    restart_reconstruction_rmse: NDArray[np.float64]
    completed_nmf_iterations: int


def _validate_control_program_inputs(
    expression: torch.Tensor,
    cell_nuisance_var: torch.Tensor,
) -> None:
    """Validate the numerical entry point after the caller aligns cell IDs."""
    if expression.ndim != 2 or min(expression.shape) == 0:
        raise ValueError("Control expression must be a nonempty matrix")
    if cell_nuisance_var.ndim != 2 or cell_nuisance_var.shape[0] != expression.shape[0]:
        raise ValueError("Cell measurements must match the expression rows")
    if (
        expression.device.type != "cuda"
        or cell_nuisance_var.device != expression.device
        or expression.dtype != torch.float32
        or cell_nuisance_var.dtype != torch.float32
    ):
        raise ValueError("Both inputs must be float32 tensors on the same GPU")
    if (
        torch.isfinite(expression).all() & torch.isfinite(cell_nuisance_var).all()
    ).item() is False:
        raise ValueError("Expression and cell measurements must be finite")


@torch.no_grad()
def _fit_control_programs(
    expression: torch.Tensor,
    cell_nuisance_var: torch.Tensor,
    config: ControlProgramFitConfig,
    *,
    seed: int,
) -> ControlProgramFitResult:
    """Regress cell measurements, learn consensus programs, and refit cell weights.

    Inputs are (cells, genes) expression and (cells, measurements) covariates.
    The caller aligns their IDs and establishes the Torch random-generator state.
    seed supplies the recorded KMeans seed; Torch uses its existing generator.

    With D = [ones, cell_nuisance_var], the normalized-expression reconstruction
    is cell_weights @ programs - gene_offsets + D @ regression_coefficients.
    """
    # 1. Validate external tensors once, then keep intermediate arrays on CUDA.
    _validate_control_program_inputs(expression, cell_nuisance_var)
    residuals, coefficients = _regress_control_expression(expression, cell_nuisance_var)
    values, gene_offsets = _shift_residuals_for_nmf(residuals)
    del residuals
    if torch.isfinite(values).all().item() is False:
        raise FloatingPointError("Adjusted control expression is nonfinite")

    # 2. Fit candidate programs together and release their cell weights.
    # Each initial W belongs to its own H; consensus receives a separate W fit.
    programs, restart_weights, restart_rmse, iterations = _fit_nmf_restarts(
        values, config
    )
    del restart_weights

    # 3. Only candidate gene programs move to CPU for clustering.
    consensus = build_control_program_consensus(programs, config, seed=seed)
    del programs
    cell_weights, cell_rmse = _refit_cell_program_weights(
        values, consensus.programs, config
    )
    del values

    # 4. Return CPU arrays ready for the calling stage to save with their IDs.
    return ControlProgramFitResult(
        consensus=consensus,
        cell_program_weights=cell_weights.cpu().numpy(),
        cell_reconstruction_rmse=cell_rmse.cpu().numpy(),
        regression_coefficients=coefficients.cpu().numpy(),
        gene_offsets=gene_offsets.cpu().numpy(),
        restart_reconstruction_rmse=restart_rmse.cpu().numpy(),
        completed_nmf_iterations=iterations,
    )


@build(config=ControlProgramFitConfig)
def fit_ctrl_programs(
    context: StageContext[ControlProgramFitConfig],
) -> None:
    """Learn consensus ctrl programs and their coeffs per cell ."""

    # 1. Read normalized expression and its cell and gene identities
    with (
        context.input_file("control_expression").open() as stream,
        np.load(stream, allow_pickle=False) as archive,
    ):
        expression = archive["expression"]
        cell_ids = archive["cell_ids"]
        gene_ids = archive["gene_ids"]

    # 2. Read the standardized nuisance variables for those same cells
    with (
        context.input_file("control_nuisance_variables").open() as stream,
        np.load(stream, allow_pickle=False) as archive,
    ):
        z_ctrl_nuisance = archive["z_ctrl_nuisance"]
        nuisance_cell_ids = archive["nuisance_cell_ids"]

    if not np.array_equal(cell_ids, nuisance_cell_ids):
        raise ValueError("Cell IDs differ")

    # 3. Run regression, NMF, consensus clustering, and the final refit
    # VIPER est the random seed b4 invoking this stage
    result = _fit_control_programs(
        torch.from_numpy(expression).to("cuda"),
        torch.from_numpy(z_ctrl_nuisance).to("cuda"),
        context.config,
        seed=torch.initial_seed(),
    )

    consensus = result.consensus

    np.savez(
        context.outputs["control_programs"],
        cell_ids=cell_ids,
        gene_ids=gene_ids,
        programs=consensus.programs,
        cell_program_weights=result.cell_program_weights,
        cell_reconstruction_rmse=result.cell_reconstruction_rmse,
        regression_coefficients=result.regression_coefficients,
        gene_offsets=result.gene_offsets,
        normalized_restart_programs=consensus.normalized_restart_programs,
        cluster_assignments=consensus.cluster_assignments,
        restart_coverage=consensus.restart_coverage,
        retained_cluster_ids=consensus.retained_cluster_ids,
        restart_reconstruction_rmse=result.restart_reconstruction_rmse,
        completed_nmf_iterations=result.completed_nmf_iterations,
    )
