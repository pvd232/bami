"""Prepare normalized control expression for learning control-state programs ."""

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
    """Return control expression and its matching cell and gene IDs ."""
    # 1. Find control cells among the rows retained in the normalized atlas.
    labels = slim_atlas.read_obs_column("gene")
    control_rows = np.flatnonzero(labels == control_label).astype(np.int32)

    # 2. Read normalized expression in the control panel's saved gene order.
    expression = slim_atlas.read_X_rows_cols(row_idx=control_rows, col_idx=gene_columns)

    # 3. Return the identities that describe the matrix's rows and columbs.
    cell_ids = slim_atlas.obs_names[control_rows]
    gene_ids = slim_atlas.var_names[gene_columns]

    return expression, cell_ids, gene_ids


class ControlExpressionConfig(BuildConfig):
    control_label: str = "non-targeting"


@build(config=ControlExpressionConfig)
def prepare_control_expression(
    context: StageContext[ControlExpressionConfig],
) -> None:
    """Save nromalized control expression with matching cell and gene IDs ."""

    # 1. Read the selected gene cols from the saved control panel.
    panel = TypeAdapter(GenePanel).validate_json(
        context.input_file("control_panel").read_text()
    )
    gene_cols = np.asarray(panel["gene_columns"], dtype=np.int32)

    # 2. Read the control cells and selected genes from the normalized atlas.
    with (
        context.input_file("slim_atlas").open() as stream,
        FastH5ADLoader(stream) as slim_atlas,
    ):
        expression, cell_ids, gene_ids = _read_control_expression(
            slim_atlas, gene_cols, context.config.control_label
        )

    # 3. Save the matrix and its two ID arrays under separate names.slice
    np.savez(
        context.outputs["control_expression"],
        expression=expression,
        cell_ids=cell_ids,
        gene_ids=gene_ids,
    )
