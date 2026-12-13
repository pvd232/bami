"""Calculate and standardize nuisance variables for control cells.

Store mito% RNA and immediate-early gene (IEG) expression in the control expression matrix
"""

from typing import TypedDict

import numpy as np
from pydantic import TypeAdapter
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.atlas import control_mask
from bami.data.fast_h5ad import FastH5ADLoader


class IEG(TypedDict):
    """Gene symbols used to calculate the IEG expression score ."""

    symbols: list[str]


@build(config=BuildConfig)
def prepare_control_nuisance(context: StageContext[BuildConfig]) -> None:
    """Calculate mitochondrial percent and IEG scores for control cells"""

    # 1. Recover the cell identities and order from the saved expression matrix
    with (
        context.input_file("control_expression").open() as stream,
        np.load(stream) as archive,
    ):
        nuisance_cell_ids = archive["cell_ids"]

    ieg = TypeAdapter(IEG).validate_json(
        context.input_file("immediate_early_genes").read_text()
    )
    symbols = ieg["symbols"]

    with (
        context.input_file("slim_atlas").open() as stream,
        FastH5ADLoader(stream) as atlas,
    ):
        # 2. Recover the same control cells from the normalized atlas
        rows = np.flatnonzero(control_mask(atlas)).astype(np.int32)

        if rows.size == 0 or not np.array_equal(atlas.obs_names[rows], nuisance_cell_ids):
            raise ValueError("Atlas controls differ from saved exp rows")

        # 3. Read mito RNA % from the obs metadata
        mito_percent = atlas.read_obs_column("mitopercent")[rows]

        # 4. Resolve IEG symbols to atlas col positions and record absent sybols and reject ambigous mappings
        atlas_symbols = atlas.read_var_column("gene_name").astype(str)
        cols: list[int] = []
        present: list[str] = []
        missing: list[str] = []

        if len(set(symbols)) != len(symbols):
            raise ValueError("IEG symbols must be unique")

        for symbol in symbols:
            matches = np.flatnonzero(atlas_symbols == symbol)
            if matches.size > 1:
                raise ValueError(f"Ambiguous gene symbol: {symbol}")
            elif matches.size == 0:
                missing.append(symbol)
            else:
                cols.append(int(matches[0]))
                present.append(symbol)

        if len(cols) == 0:
            raise ValueError("no IEG symbols")

        # 5. Avg norm exp across the selected IEG cols
        # Reducing the gene axis produces one score per cell.
        ieg_cols = np.asarray(cols, dtype=np.int32)
        ieg_exp = atlas.read_X_rows_cols(row_idx=rows, col_idx=ieg_cols)
        ieg_score = ieg_exp.mean(axis=1, dtype=np.float64)
        ieg_gene_ids = atlas.var_names[ieg_cols]

    # 6. Assemble (cells, 2), then standardize each var across cells
    # Reducing axis 0 produces one mean and stdev per variable
    vals = np.column_stack((mito_percent, ieg_score))

    if not np.isfinite(vals).all():
        raise ValueError("Nuisance vars must be finite")

    means = vals.mean(axis=0)
    stds = vals.std(axis=0, ddof=0)

    if np.any(stds <= 0.0):
        raise ValueError("Nuisance vars must vary across ctrl cells")

    z_ctrl_nuisance = ((vals - means) / stds).astype(np.float32)

    # 7. Save the regression inputs and their std parameters
    np.savez(
        context.outputs["control_nuisance_variables"],
        nuisance_cell_ids=nuisance_cell_ids,
        nuisance_names=np.asarray(["mito_percent", "ieg_score"]),
        raw_ctrl_nuisance=vals,
        z_ctrl_nuisance=z_ctrl_nuisance,
        means=means,
        stds=stds,
        ieg_symbols=np.asarray(present, dtype=str),
        missing_ieg_symbols=np.asarray(missing, dtype=str),
        ieg_gene_ids=ieg_gene_ids,
    )
