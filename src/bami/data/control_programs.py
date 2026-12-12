"""Extract normalized expression for control cells and selected genes.

Later fits can use this matrix to learn which genes vary together across
control cells. Saving the smaller dataset lets those fits reuse the same input.
"""

from dataclasses import dataclass

import numpy as np
import torch
from numpy.typing import NDArray
from pydantic import Field, TypeAdapter, model_validator
from sklearn.cluster import KMeans
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.fast_h5ad import FastH5ADLoader
from bami.data.gene_panels import GenePanel


def _read_control_expression(
    slim_atlas: FastH5ADLoader,
    gene_columns: np.ndarray,
    control_label: str,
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
    # obs["gene"] labels each cell's perturbation; control_label identifies controls.
    labels = slim_atlas.read_obs_column("gene")
    control_rows = np.flatnonzero(labels == control_label).astype(np.int32)

    # 2. Extract existing normalized values for these cells and selected genes.
    # The requested column order preserves the order saved by gene selection.
    expression = slim_atlas.read_X_rows_cols(row_idx=control_rows, col_idx=gene_columns)

    # 3. Keep IDs aligned so expression[i, j] belongs to cell_ids[i], gene_ids[j].
    cell_ids = slim_atlas.obs_names[control_rows]
    gene_ids = slim_atlas.var_names[gene_columns]

    return expression, cell_ids, gene_ids


class ControlExpressionConfig(BuildConfig):
    """Choose which perturbation label identifies control cells."""

    control_label: str = "non-targeting"


@build(config=ControlExpressionConfig)
def prepare_control_expression(
    context: StageContext[ControlExpressionConfig],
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
        expression, cell_ids, gene_ids = _read_control_expression(
            slim_atlas, gene_cols, context.config.control_label
        )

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
    expression: torch.Tensor, cell_nuisance_var: torch.Tensor
) -> tuple[torch.Tensor, torch.Tensor]:
    """Predict each gene's expression from the chosen cell measurements,
    then subtract that prediction from the observed expression .

    expression has shape (cells, genes).
    cell_nuisance_var has shape (cells, measurements), in matching cell order.

    The calling stage supplies finite float32 tensors on the same CUDA device.
    Return signed residuals and coefficients on that device.
    Coefficient row zero contains the intercept and subsequent rows follow cell_nuisance_var.
    """
    if (
        expression.device.type != "cuda"
        or cell_nuisance_var.device != expression.device
    ):
        raise ValueError("Expression and measurements must share a CUDA device")

    # 1. Build the regression inputs directly on the expression tensor's GPU.
    # Keep column 0 equal to one so each gene can have a learned intercept.
    # Put the cell measurements in columns 1 onward.

    design = torch.ones(
        expression.shape[0],
        cell_nuisance_var.shape[1] + 1,
        dtype=expression.dtype,
        device=expression.device,
    )
    design[:, 1:] = cell_nuisance_var

    # 2. GPU regression -> coefficients = pseudoinverse(D.T @ D) @ (D.T @ expression).
    # With two measurements, the matrix being inverted is only 3 x 3.
    # The large multiplication against every cell and gene also runs on CUDA.def
    design_transposed = design.T
    gram = design_transposed @ design
    cross_prods = design_transposed @ expression
    coeffs = torch.linalg.pinv(gram) @ cross_prods

    # 3. Subtract each cell's fitted expression for every gene.
    # Both returned tensors stay on CUDA so subseqnet numerical helpers can consume them directly.
    residual_expr = expression - design @ coeffs

    return residual_expr, coeffs


@torch.no_grad()
def _shift_residuals_for_nmf(
    residual_expression: torch.Tensor,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Add a constant to each gene's residuals to make them nonnegative.

    Input:
        residual_expression: (cells, genes), on CUDA.

    Returns:
        values: (cells, genes), the nonnegative matrix supplied to NMF.
        gene_offsets: (genes,), the constant added to each gene's column.

    Both outputs remain on the input device.
    """
    # 1. Find each gene's lowest residual across all control cells.
    # Reducing the cell axis leaves one minimum per gene.
    gene_minimum = residual_expression.amin(dim=0)

    # 2. For a negative minimum, choose the offset that brings it to zero.
    # Genes whose minimum is already nonegative receive an offset of zero.
    gene_offsets = (-gene_minimum).clamp_min(0.0)

    # 3. Add each gene's offset to that gene in every cell.
    # Broadcasting applies the (genes, ) offsets across the cell rows.
    values = residual_expression + gene_offsets

    return values, gene_offsets


def _update_programs(
    programs: torch.Tensor,
    cell_program_weights: torch.Tensor,
    values: torch.Tensor,
    epsilon: float,
    l1_penalty: float,
    l2_penalty: float,
) -> torch.Tensor:
    """Update each program's gene weights across all NMF restarts.

    values: (cells, genes), shared across restarts.
    cell_program_weights: (restarts, cells, components), program activity in each cell.
    programs: (restarts, components, genets), gene weights for each program.

    The caller supplies nonegative float32 tensors on the same CUDA device,
    nonegative penalties, and a positive epsilon.

    Return updated gene weights with the same shape and device as programs.
    """
    transposed_cell_program_weights = cell_program_weights.transpose(1, 2)
    numerator = torch.matmul(
        transposed_cell_program_weights,
        values.unsqueeze(0),
    )

    # 2. Calculate how much the current gene weights explain in that sum.
    # First form a small component-by-component matrix for each restart.
    # This mul order avoids constructing a full (n x G) reconstruction for every restart during the update.
    cell_program_weight_gram = torch.matmul(
        transposed_cell_program_weights, cell_program_weights
    )
    denom = torch.matmul(cell_program_weight_gram, programs)

    # 3. Increase weights where the weighted input exceeds the current estimate
    # L1 adds a const penlaty, L2 adds a penlaty proportional to each weight.torch# epsilon keeps the denom positive
    denom = denom + l1_penalty + l2_penalty * programs + epsilon

    return programs * (numerator / denom)


def _update_cell_program_weights_from_products(
    cell_program_weights: torch.Tensor,
    numerator: torch.Tensor,
    program_gram: torch.Tensor,
    epsilon: float,
    l1_penalty: float,
    l2_penalty: float,
) -> torch.Tensor:
    """Update cell weights using previously calculated matrix products.

    cell_program_weights: (restarts, cells, programs).
    numerator: (restarts, cells, programs), equal to X @ H.T.
    program_gram: (restarts, programs, programs), equal to H @ H.T.

    Inputs share their dtype and CUDA device.
    Return updated weights with the same shape as cell_program_weights.
    """
    # 1. Calculate the reconstructed weighted sums through the small Gram
    # matrix, then add the configured penalties and denominator stabilizer.
    denominator = cell_program_weights @ program_gram
    denominator = denominator + l1_penalty + l2_penalty * cell_program_weights + epsilon

    # 2. Scale each weight by observed weighted sums divided by the
    # corresponding reconstructed sums.
    return cell_program_weights * (numerator / denominator)


def _update_cell_program_weights(
    cell_program_weights: torch.Tensor,
    programs: torch.Tensor,
    values: torch.Tensor,
    epsilon: float,
    l1_penalty: float,
    l2_penalty: float,
) -> torch.Tensor:
    """Update each cell's program activities across all NMF restarts
        values:   (cells, genes), shared across restarts.
        programs: (restarts, components, genes), fixed during this update.
        cell_program_weights:   (restarts, cells, components), activities being updated.

    The caller supplies nonnegative float32 tensors on the same CUDA device,
    nonnegative penalties, and a positive epsilon.

    Return updated activities with the same shape and device as cell_program_weights.
    """

    # 1. For each cell and program, multiply the input gene values by that program's gene weights, then sum across genes.
    # The result has one value per restart, cell, and program.
    transposed_programs = programs.transpose(1, 2)
    numerator = torch.matmul(
        values.unsqueeze(0),
        transposed_programs,
    )

    # 2. Calculate the same weighted sums for update, programs @ programs.T measures overlap between pairs of programs.
    # Multiplying this small matrix by cell_program_weights avoids constructing a full cell-by-gene reconstruction for every restart.
    program_gram = torch.matmul(programs, transposed_programs)
    return _update_cell_program_weights_from_products(
        cell_program_weights, numerator, program_gram, epsilon, l1_penalty, l2_penalty
    )


class ControlProgramFitConfig(BuildConfig):
    """Choose the size, update budget, and penalties for the GPU fits.

    n_programs: gene patterns fitted in each restart.
    n_restarts: independently initialized fits processed toegether.
    max_iterations; n¨mber of alternating updates in htis initial fitter.
    program_regularization: penalty strength for program gene wieghts.
    cell_weight_regularization: penalty strngth for cell program weights.
    l1_ratio: fraction of each penlty assigned to L1; the remainder uses L2.
    compile_updates: enable Torch compilation of the repeated update functions.
    initialization_scale: starting weight update multiplier
    epsilon: stability minimum value added to denominator during updates
    """

    n_programs: int = Field(default=30, gt=0)
    n_restarts: int = Field(default=12, gt=1)
    max_iterations: int = Field(default=500, gt=0)
    program_regularization: float = Field(default=10.0, ge=0.0, allow_inf_nan=False)
    cell_weight_regularization: float = Field(default=0.0, ge=0.0, allow_inf_nan=False)
    l1_ratio: float = Field(default=1.0, ge=0.0, le=1.0)
    compile_updates: bool = True
    initialization_scale: float = Field(
        default=0.1,
        gt=0.0,
        allow_inf_nan=False,
        description="Multiplier applied to the absolute normal random draws.",
    )
    epsilon: float = Field(
        default=1.0e-9,
        gt=0.0,
        allow_inf_nan=False,
        description="Constant added to update denominators and min allowed entry in either learned matrix",
    )
    max_factor_value: float = Field(
        default=1.0e4,
        gt=0.0,
        allow_inf_nan=False,
        description="Maximum allowed entry in either learned matrix.",
    )
    check_every: int = Field(
        default=10, gt=0, description="Number of updates b/w numerical checks."
    )
    target_mean_rmse: float = Field(
        default=1.0e-4,
        gt=0.0,
        allow_inf_nan=False,
        description="Stop when the mean reconstruction RMSE across reastarts falls below this abs threshold",
    )
    consensus_initializations: int = Field(
        default=10,
        gt=0,
        description="Number of KMeans initializations on the candidate programs.",
    )
    consensus_max_iterations: int = Field(
        default=300,
        gt=0,
        description="Maximum KMeans iterations per initialization.",
    )
    consensus_tolerance: float = Field(
        default=1.0e-4,
        ge=0.0,
        allow_inf_nan=False,
        description="KMeans convergence tolerance for changes in cluster centers.",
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
        description="Starting value of every cell weight during the final refit.",
    )

    @model_validator(mode="after")
    def validate_factor_bounds(self) -> ControlProgramFitConfig:
        """Require the upper weight bound to reach the lower bound ."""
        if self.max_factor_value < self.epsilon:
            raise ValueError("max_factor_value m¨st be at least epsilon")
        return self


@torch.no_grad()
def _estimate_nmf_rmse(
    values: torch.Tensor,
    cell_program_weights: torch.Tensor,
    programs: torch.Tensor,
    input_squared_norm: torch.Tensor,
) -> torch.Tensor:
    """Estimate reconstruction RMSE for every restart using small products.

    values: (cells, genes).
    cell_program_weights: (restarts, cells, programs).
    programs: (restarts, programs, genes).
    input_squared_norm: scalar sum of squared input values, computed once.

    Return (restarts,) on the GPU. Matrix products use float32; sums use
    float64. Cancellation can affect small errors, so direct residuals
    confirm every proposed early stop.
    """
    # 1. Calculate the cross term between observed and reconstructed values.
    # W.T @ X has shape (restarts, programs, genes).
    # Multiplying by H and summing gives <X, W @ H> for each restart.
    transposed_weights = cell_program_weights.transpose(1, 2)
    weighted_values = transposed_weights @ values.unsqueeze(0)
    cross_term = (weighted_values * programs).sum(
        dim=(1, 2),
        dtype=torch.float64,
    )

    # 2. Calculate the squared size of each reconstructed matrix through
    # two small (restarts, programs, programs) matrices.
    # This avoids creating all restart-by-cell-by-gene reconstructions.
    weight_gram = transposed_weights @ cell_program_weights
    program_gram = programs @ programs.transpose(1, 2)
    reconstruction_squared_norm = (weight_gram * program_gram).sum(
        dim=(1, 2),
        dtype=torch.float64,
    )

    # 3. Expand ||X - W @ H||², divide by the number of expression values,
    # then take the square root separately for each restart.
    squared_error = (
        input_squared_norm - 2.0 * cross_term + reconstruction_squared_norm
    ).clamp_min(0.0)

    return (squared_error / values.numel()).sqrt()


@torch.no_grad()
def _measure_nmf_rmse(
    values: torch.Tensor,
    cell_program_weights: torch.Tensor,
    programs: torch.Tensor,
) -> torch.Tensor:
    """Measure reconstruction RMSE directly for every restart.

    Inputs share the shapes used by _estimate_nmf_rmse.
    Return (restarts,) as float64 values on the same GPU.

    Process one restart at a time so the residual matrix has shape
    (cells, genes). Direct subtraction avoids cancellation between the
    large squared norms used by the compact estimate.
    """
    errors = torch.empty(
        programs.shape[0],
        dtype=torch.float64,
        device=values.device,
    )
    root_value_count = values.numel() ** 0.5

    # 1. Reconstruct one restart and subtract its prediction from X.
    # addmm computes beta * X + alpha * (W @ H).
    for restart in range(programs.shape[0]):
        residuals = torch.addmm(
            values,
            cell_program_weights[restart],
            programs[restart],
            beta=1.0,
            alpha=-1.0,
        )

        # 2. The Euclidean norm is sqrt(sum of squared residuals).
        # Dividing by sqrt(cells * genes) gives reconstruction RMSE.
        errors[restart] = (
            torch.linalg.vector_norm(residuals, dtype=torch.float64) / root_value_count
        )

    # 3. Reject invalid diagnostic values before using them to stop or save.
    if torch.isfinite(errors).all().item() is False:
        raise FloatingPointError("NMF reconstruction error is nonfinite")

    return errors


@torch.no_grad()
def _initialize_nmf_factors(
    values: torch.Tensor,
    config: ControlProgramFitConfig,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Create starting gene weights and cell weights for every restart.

    values supplies the cell count, gene count, dtype, and CUDA device.
    VIPER supplies the seeded random-generator state.

    Return:
        programs: (restarts, programs, genes).
        cell_program_weights: (restarts, cells, programs).

    Draw cell weights first, then gene weights, preserving the existing
    random-number sequence.
    """
    cells, genes = values.shape

    # 1. Give every cell a starting weight for each program in each restart.
    # Absolute normal draws produce nonnegative values; the configured
    # scale controls their initial magnitude.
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

    # 2. Give every program a starting weight for each gene.
    # These draws follow the cell-weight draws in the same random stream.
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
def _fit_nmf_restarts(
    values: torch.Tensor,
    config: ControlProgramFitConfig,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, int]:
    """Fit independent NMF restarts together on CUDA.

    values: finite nonnegative float32 expression, shaped (cells, genes).
    VIPER initializes the random generator before this function runs.

    Return:
        programs: (restarts, programs, genes), float32 CUDA tensor.
        cell_program_weights: (restarts, cells, programs), float32 CUDA tensor.
        rmse: (restarts,), directly measured float64 CUDA tensor.
        completed_iterations: number of alternating update pairs performed.

    Check the absolute mean RMSE across restarts every check_every updates.
    Confirm early stopping through direct residuals and measure final errors
    after reaching the iteration limit.
    """
    if values.ndim != 2 or min(values.shape) == 0:
        raise ValueError("NMF input must be a nonempty matrix")
    if values.device.type != "cuda" or values.dtype != torch.float32:
        raise ValueError("NMF input must be a float32 CUDA tensor")
    if torch.any(~torch.isfinite(values) | (values < 0)).item():
        raise ValueError("NMF input must contain finite nonnegative values")

    epsilon = config.epsilon
    programs, cell_program_weights = _initialize_nmf_factors(values, config)

    # 2. Split each matrix's penalty into a constant L1 term and a
    # weight-proportional L2 term. l1_ratio=1 assigns everything to L1.
    l1_program = config.program_regularization * config.l1_ratio
    l2_program = config.program_regularization * (1.0 - config.l1_ratio)
    l1_cell = config.cell_weight_regularization * config.l1_ratio
    l2_cell = config.cell_weight_regularization * (1.0 - config.l1_ratio)

    # 3. Prepare compiled update functions once and reuse them.
    # Each update still processes every restart through batched products.
    update_programs = _update_programs
    update_cells = _update_cell_program_weights
    if config.compile_updates:
        update_programs = torch.compile(update_programs)
        update_cells = torch.compile(update_cells)

    # 4. Cache the input's squared norm because X stays fixed throughout.
    # Keep a GPU flag that remembers every invalid update until checked.
    input_squared_norm = torch.linalg.vector_norm(
        values,
        dtype=torch.float64,
    ).square()
    finite_updates = torch.ones(
        (),
        dtype=torch.bool,
        device=values.device,
    )

    for iteration in range(config.max_iterations):
        # 5. Update gene weights using the current cell weights, then update
        # cell weights using those newly computed gene weights.
        programs = update_programs(
            programs,
            cell_program_weights,
            values,
            epsilon,
            l1_program,
            l2_program,
        )
        cell_program_weights = update_cells(
            cell_program_weights,
            programs,
            values,
            epsilon,
            l1_cell,
            l2_cell,
        )

        # 6. Preserve evidence of invalid values before clipping.
        # Both learned matrices obey the configured lower and upper bounds.
        finite_updates &= (
            torch.isfinite(programs).all() & torch.isfinite(cell_program_weights).all()
        )
        programs.clamp_(min=epsilon, max=config.max_factor_value)
        cell_program_weights.clamp_(
            min=epsilon,
            max=config.max_factor_value,
        )

        # 7. Synchronize with Python only at scheduled checks or completion.
        # Expression and learned matrices remain on the GPU.
        completed_iterations = iteration + 1
        check_due = (
            completed_iterations % config.check_every == 0
            or completed_iterations == config.max_iterations
        )
        if check_due:
            if finite_updates.item() is False:
                raise FloatingPointError("NMF produced a nonfinite factor")

            # The final measurement below evaluates the completed fit directly.
            if completed_iterations == config.max_iterations:
                break

            # 8. Screen for a sufficiently small mean error using the compact
            # calculation. Invalid estimates also trigger direct evaluation.
            estimated_rmse = _estimate_nmf_rmse(
                values,
                cell_program_weights,
                programs,
                input_squared_norm,
            )
            estimated_mean = estimated_rmse.mean()
            confirm_error = torch.logical_or(
                estimated_mean < config.target_mean_rmse,
                ~torch.isfinite(estimated_mean),
            )

            # 9. Accept early stopping only after measuring actual residuals.
            # Average the individual restart RMSEs after taking their roots.
            if confirm_error.item():
                rmse = _measure_nmf_rmse(
                    values,
                    cell_program_weights,
                    programs,
                )
                if rmse.mean().item() < config.target_mean_rmse:
                    return (
                        programs,
                        cell_program_weights,
                        rmse,
                        completed_iterations,
                    )

    # 10. Reaching the update limit still produces a measured final error.
    rmse = _measure_nmf_rmse(
        values,
        cell_program_weights,
        programs,
    )
    return programs, cell_program_weights, rmse, config.max_iterations


@dataclass(frozen=True)
class ControlProgramConsensus:
    """Store retained gene patterns and their relationship to the NMF fits.

    programs:
        (retained_programs, genes), fitted cluster centers after filtering.
    normalized_restart_programs:
        (restarts, programs_per_restart, genes), candidates used for clustering.
    clustering_assignments:
        (restarts, programs_per_restart), cluster ID of each candidate.
    restart_coverage:
        (clusters,), fraction of restarts represented in each cluster.
    retained_cluster_ids:
        (retained_programs,), cluster IDs in the row order of programs.

    All arrays reside on CPU. Gene columns retain the input gene order.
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
    """Group similar gene patterns and retain clusters seen across restarts.

    programs is the finite nonnegative output of _fit_nmf_restarts, shaped
    (restarts, programs_per_restart, genes).

    The calling stage supplies its recorded seed for KMeans initialization.
    Fit Euclidean KMeans to gene-weight vectors normalized to unit length.
    Return retrained centers and the arrays needed to trace their membership.
    """
    restarts, programs_per_restart, genes = programs.shape

    # 1. Copy the learned gene patterns to CPU for this small clustering step.
    # With 12 restarts, 30 programs, and 2,000 genes, this is 720K values.
    # The cell-by-gene expression matrix remains on the GPU.
    program_array = programs.detach().cpu().numpy()

    # 2. Scale each candidate by its Euclidean length.
    # Patterns such as [2, 4, 0] and [20, 40, 0] then become identical.
    # This lets clustering compare the relative weights assigned to genes.
    lengths = np.linalg.norm(program_array, axis=2, keepdims=True)
    if np.any(~np.isfinite(lengths) | (lengths <= 0.0)):
        raise FloatingPointError("Program lengths must be finite and positive")

    normalized_programs = np.ascontiguousarray(
        program_array / lengths, dtype=np.float32
    )

    # 3. Give KMeans one candidate program per row.
    # Reshape (restarts, programs, genes) into (candidate_programs, genes).
    # Each row contains one program's gene weights from one restart.
    # This ordering lets us recover each candidate's restart afterward.
    candidates = normalized_programs.reshape(
        restarts * programs_per_restart,
        genes,
    )

    # 4. Fit cluster centers from the pooled candidates.
    # KMeans tries the configured number of initializations and selects the fit with the lowest within-cluster squared-distance total.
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

    centers = np.asarray(clustering.cluster_centers_, dtype=np.float32)

    # 5. Count each restart once for every sluter it contributes to
    # If one restart places three programs in the same cluster, that restart contributes one coverage vote to that cluster.
    coverage = np.zeros(config.n_programs, dtype=np.float32)
    for restart_assignments in assignments:
        coverage[np.unique(restart_assignments)] += 1.0
    coverage /= restarts

    # 6. Retain clusters represented  enough seperate NMF fits.
    # With 12 restarts and minumum coverage 0.7, at least 9 must contribute.
    retained_cluster_ids = np.flatnonzero(
        coverage >= config.minimum_restart_coverage
    ).astype(np.int32)

    if retained_cluster_ids.size == 0:
        raise ValueError("Restart coverage filtering retained zero programs")

    # 7. Keep the selected fitted centers in the same order as their IDs
    # Clipping removes possible tiny negative values from numerical rounding b4 affected centers become fixed inputs to nonnegative fitting.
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


@torch.no_grad()
def _refit_cell_program_weights(
    values: torch.Tensor,
    programs: NDArray[np.float32],
    config: ControlProgramFitConfig,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Fit each cell's weights while holding the consensus programs fixed.

    values:
        (cells, genes), validated nonnegative float32 expression on CUDA.
    programs:
        (retained_programs, genes), nonnegative CPU array from consensus. Gene columns follow the same order as values.

    Perform exactly config.max_iterations updates with zero explicit L1 and L2 penalties

    Return:
        cell_program_weights: (cells, retained_programs), float32 on CUDA.
        cell_rmse: (cells,), reconstruction RMSE per cell, float64 on CUDA.
    """
    # 1. Transfer the retained gene patterns to the expression matrix's GPU.
    # The leading dimension of size one represents this single fixed set of programs
    # and lets us reuse the batched update calculation.
    program_tensor = torch.as_tensor(programs, dtype=values.dtype, device=values.device)
    batched_programs = program_tensor.unsqueeze(0)
    transposed_programs = batched_programs.transpose(1, 2)

    # 2. Calculate products that stay unchanged throughout this refit.
    # numerator: (1, cells, retained_programs).
    # program_gram: batched_programs @ transposed_programs
    numerator = values.unsqueeze(0) @ transposed_programs
    program_gram = batched_programs @ transposed_programs

    # 3. Start every coefficient at the configured positive value.
    # The gene patterns are already learned; this step fits cell weights.
    cell_program_weights = torch.full_like(numerator, config.refit_initial_weight)

    update_cells = _update_cell_program_weights_from_products
    if config.compile_updates:
        update_cells = torch.compile(update_cells)

    finite_updates = torch.ones((), dtype=torch.bool, device=values.device)

    # 4. Reuse the. fixed products while updating each cell's coeffs.
    for iteration in range(config.max_iterations):
        cell_program_weights = update_cells(
            cell_program_weights,
            numerator,
            program_gram,
            config.epsilon,
            0.0,
            0.0,
        )
        # 5. Remember invalid arithmetic before applying the weight bounds.
        finite_updates &= torch.isfinite(cell_program_weights).all()
        cell_program_weights.clamp_(
            min=config.epsilon,
            max=config.max_factor_value,
        )

        completed_iterations = iteration + 1
        if (
            completed_iterations % config.check_every == 0
            or completed_iterations == config.max_iterations
        ) and finite_updates.item() is False:
            raise FloatingPointError("Cell-weight refit produced a nonfinite value")

    # 6. Remove the singleton restart dimension and reconstruct expression.
    # residuals has one row per cell and one column per selected gene.
    fitted_weights = cell_program_weights[0]
    residuals = torch.addmm(
        values,
        fitted_weights,
        program_tensor,
        beta=1.0,
        alpha=-1.0,
    )

    # 7. Reduce across genes to measure reconstruction error for each cell.
    # Float64 accumulation improves the precision of this final diagnostic.
    cell_rmse = torch.linalg.vector_norm(
        residuals,
        dim=1,
        dtype=torch.float64,
    ) / (values.shape[1] ** 0.5)

    if torch.isfinite(cell_rmse).all().item() is False:
        raise FloatingPointError("Cell reconstruction error is nonfinite")

    return fitted_weights, cell_rmse


@dataclass(frozen=True)
class ControlProgramFitResult:
    """Store fitted programs, cell weights, and numerical diagnostics .

    consensus:
        Retained gene patterns and their membership across NMF restarts.
    cell_program_weights:
        (cells, retained_programs), coefficients for the retained patterns.
    cell_reconstruction_rmse:
        (cells,), reconstruction error across genes for each cell.
    regression_coefficients:
        (measurements + 1, genes) with the intercept in row zero.
    gene_offsets:
        (genes,), constants added to regression residuals before NMF.
    restart_reconstruction_rmse:
        (restarts,), final reconstruction error for each initial NMF fit.
    completed_nmf_iterations:
        Alternating update pairs peformed during the initial NMF fits.

    Arrays reside on CPU. Cell rows and gene columns preserve input order.
    """

    consensus: ControlProgramConsensus
    cell_program_weights: NDArray[np.float32]
    cell_reconstruction_rmse: NDArray[np.float64]
    regression_coefficients: NDArray[np.float32]
    gene_offsets: NDArray[np.float32]
    restart_reconstruction_rmse: NDArray[np.float64]
    completed_nmf_iterations: int    consensus: ControlProgramConsensus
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
    """Check matrix dims, CUDA placement, dtype and finite values .
    
    The calling stage establishes cell identity and row order before this
    check. These checks establish numerical requirements for regression.
    """
    if expression.ndim != 2 or min(expression.shape) == 0:
        raise ValueError("Control expression must be a nonempty matrix")

    if (
        cell_nuisance_var.ndim != 2
        or cell_nuisance_var.shape[0] != expression.shape[0]
    ):
        raise ValueError("Cell measurements must match the expression rows")

    if (
        expression.device.type != "cuda"
        or cell_nuisance_var.device != expression.device
        or expression.dtype != torch.float32
        or cell_nuisance_var.dtype != torch.float32
    ):
        raise ValueError("Both inputs must be float32 tensors on the same GPU")

    if (
        torch.isfinite(expression).all()
        & torch.isfinite(cell_nuisance_var).all()
    ).item() is False:
        raise ValueError("Expression and cell measurements must be finite")

    