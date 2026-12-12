"""Extract normalized expression for control cells and selected genes.

Later fits can use this matrix to learn which genes vary together across
control cells. Saving the smaller dataset lets those fits reuse the same input.
"""

import numpy as np
from pydantic import TypeAdapter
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
