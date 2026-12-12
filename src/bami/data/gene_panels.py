"""Select gene panels for control-state representation ."""

import json
from typing import TypedDict

import numpy as np
import scanpy as sc
from anndata import AnnData
from pydantic import Field, TypeAdapter
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.fast_h5ad import FastH5ADLoader


class ControlPanelConfig(BuildConfig):
    control_label: str = "non-targeting"
    n_top_genes: int = Field(default=2_000, gt=0)
    span: float = Field(default=0.3, gt=0, le=1)


class _CellQcSelection(TypedDict):
    """QC fields identifying retained cells in the original atlas ."""

    source_cell_count: int
    qc_cell_count: int
    qc_cell_indices: list[int]
    qc_cell_ids: list[str]


def _select_control_rows(
    atlas: FastH5ADLoader,
    qc: _CellQcSelection,
    control_label: str,
) -> np.ndarray:
    """Validate QC alignment and select control-cell rows.

    Returns
    -------
    np.ndarray
        Original atlas row indices of QC-passing controls, stored as int32.

    Raises
    ------
    ValueError
        If QC and atlas records disagree or fewer than two controls remain.
    """
    qc_rows = np.asarray(qc["qc_cell_indices"], dtype=np.int32)

    if qc["source_cell_count"] != atlas.n_obs:
        raise ValueError("QC and atlas cell counts differ")

    if qc["qc_cell_count"] != qc_rows.size:
        raise ValueError("QC row cnt inconsistent")

    ids_match = np.array_equal(
        atlas.obs_names[qc_rows],
        qc["qc_cell_ids"],
    )
    if ids_match is False:
        raise ValueError("QC cell identities differ from the atlas")

    labels = atlas.read_obs_column("gene")
    qc_labels = labels[qc_rows]
    is_control = qc_labels == control_label
    control_rows = qc_rows[is_control]

    if control_rows.size < 2:
        raise ValueError("Gene selection requires at least two control cells")

    return control_rows


def _rank_control_genes(
    counts: np.ndarray,
    n_top_genes: int,
    span: float,
) -> np.ndarray:
    """Select genes by Seurat v3 variability across control cells.

    Parameters
    ----------
    counts : np.ndarray, shape (n_controls, n_eligible_genes)
        Raw expression counts for the selected controls and eligible genes.
    n_top_genes : int
        Number of genes to retain.
    span : float
        LOESS smoothing span used by Seurat v3.

    Returns
    -------
    np.ndarray
        Column positions within counts, ordered by increasing variability rank.

    Raises
    ------
    ValueError
        If counts contain invalid numerical values or fractional counts.
    """

    if (
        np.any(~np.isfinite(counts))
        or np.any(counts < 0)
        or np.any(counts != np.floor(counts))
    ):
        raise ValueError("Seurat v3 requires finite, nonnegative, whole-valued counts")

    control_data = AnnData(X=counts)

    sc.pp.highly_variable_genes(
        control_data,
        n_top_genes=n_top_genes,
        flavor="seurat_v3",
        span=span,
        check_values=False,
    )

    selected = np.flatnonzero(control_data.var["highly_variable"].to_numpy())
    ranks = control_data.var["highly_variable_rank"].to_numpy()
    order = np.argsort(ranks[selected], kind="stable")

    return selected[order].astype(np.int32)


@build(config=ControlPanelConfig)
def select_control_genes(
    context: StageContext[ControlPanelConfig],
) -> None:
    qc = TypeAdapter(_CellQcSelection).validate_json(
        context.input_file("cell_qc").read_text()
    )
    with (
        context.input_file("atlas").open() as stream,
        FastH5ADLoader(None, stream) as atlas,
    ):
        control_rows = _select_control_rows(
            atlas,
            qc,
            context.config.control_label,
        )
        gene_symbols = atlas.read_var_column("gene_name").astype(str)
        upper_symbols = np.char.upper(gene_symbols)

        exclusions = json.loads(context.input_file("gene_exclusions").read_text())
        excluded = np.isin(upper_symbols, exclusions["symbols"])

        for prefix in exclusions["prefixes"]:
            excluded |= np.char.startswith(upper_symbols, prefix)

        if "chr" in atlas.var_keys:
            chromosomes = np.asarray(
                [str(value).casefold() for value in atlas.read_var_column("chr")]
            )
            excluded |= np.isin(chromosomes, exclusions["chromosomes"])

        eligible_cols = np.flatnonzero(~excluded).astype(np.int32)

        if eligible_cols.size < context.config.n_top_genes:
            raise ValueError(
                f"Only {eligible_cols.size} genes remain; need {context.config.n_top_genes}"
            )

        control_counts = atlas.read_X_rows_cols(
            row_idx=control_rows, col_idx=eligible_cols
        )

        ranked_positions = _rank_control_genes(
            control_counts, context.config.n_top_genes, context.config.span
        )
        panel_cols = eligible_cols[ranked_positions]

        panel = {
            "gene_ids": atlas.var_names[panel_cols].tolist(),
            "gene_symbols": gene_symbols[panel_cols].tolist(),
            "gene_columns": panel_cols.tolist(),
        }

        context.outputs["control_panel"].write_text(
            json.dumps(panel, indent=2, allow_nan=False)
        )
