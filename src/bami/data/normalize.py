"""Gene expression normalization"""

from math import isfinite
from pathlib import Path

import h5py
import numpy as np
import pandas as pd
from anndata.io import read_elem, write_elem
from pydantic import Field, TypeAdapter
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.fast_h5ad import FastH5ADLoader
from bami.data.qc import CellQcSelection, validate_qc_selection


def normalize_log1p(
    values: np.ndarray,
    target_sum: float = 10_000.0,
) -> np.ndarray:
    """Normalize per-cell counts and apply log1p in place.

    Parameters
    ----------
    values : np.ndarray, shape (n_cells, n_genes)
        Writable float32 matrix of raw gene expression counts.
    target_sum : float, default=10_000.0
        Target library size before logarithmic transformation.
        Must be finite and positive.

    Returns
    -------
    np.ndarray, shape (n_cells, n_genes)
        The original array containing log-normalized expression.

    Raises
    ------
    ValueError
        If any count is negative or nonfinite, or any cell
        has a nonpositive library size.
    """

    if not isfinite(target_sum) or not (target_sum > 0):
        raise ValueError("target sum is invalid")
    if not np.all(values >= 0) or not np.all(np.isfinite(values)):
        raise ValueError("invalid cell gene expression raw values")

    cell_lib: np.ndarray = np.sum(values, axis=1, dtype=np.float64, keepdims=True)
    if not np.all(cell_lib > 0):
        raise ValueError("invalid cell library")

    scale_factor = (target_sum / cell_lib).astype(np.float32)
    np.multiply(scale_factor, values, out=values)
    np.log1p(values, out=values)

    return values


class NormalizeConfig(BuildConfig):
    target_sum: float = Field(default=10_000.0, gt=0, allow_inf_nan=False)
    chunk_size: int = Field(default=2048, gt=0)


def _write_normalized_atlas(
    atlas: FastH5ADLoader,
    indices: np.ndarray,
    output_path: Path,
    target_sum: float,
    chunk_size: int,
) -> None:
    """Write QC-validated cells and the complete gene axis to a normalized H5AD"""
    source = atlas.file
    if source is None:
        raise ValueError("Normalization requires an open atlas")

    obs_raw = read_elem(source["obs"])
    if isinstance(obs_raw, pd.DataFrame):
        obs = obs_raw.iloc[indices].copy()
    else:
        raise TypeError("Atlas obs must be a pandas DataFrame")
    var = read_elem(source["var"])

    qc_mask = np.zeros(atlas.n_obs, dtype=bool)
    qc_mask[indices] = True

    with h5py.File(output_path, "w") as destination:
        destination.attrs.update(
            {
                "encoding-type": "anndata",
                "encoding-version": "0.1.0",
            }
        )

        write_elem(destination, "obs", obs)
        write_elem(destination, "var", var)

        # Both control stages read scattered cells. Compress each row separately
        # to avoid decompressing unrelated cells with each selection.
        expression = destination.create_dataset(
            "X",
            shape=(indices.size, atlas.n_vars),
            dtype=np.float32,
            chunks=(1, atlas.n_vars) if indices.size and atlas.n_vars else True,
            compression="gzip",
            compression_opts=1,
        )
        expression.attrs.update(
            {
                "encoding-type": "array",
                "encoding-version": "0.2.0",
            }
        )
        written = 0

        for rows, values in atlas.iter_X_chunks(chunk_size=chunk_size):
            selected = values[qc_mask[rows]]
            if selected.shape[0] == 0:
                continue

            normalize_log1p(
                selected,
                target_sum=target_sum,
            )

            stop = written + selected.shape[0]
            expression[written:stop, :] = selected
            written = stop


@build(config=NormalizeConfig)
def normalize_atlas(context: StageContext[NormalizeConfig]) -> None:
    """Validate the QC selection and write the normalized atlas ."""
    qc = TypeAdapter(CellQcSelection).validate_json(
        context.input_file("cell_qc").read_text()
    )
    with context.input_file("atlas").open() as stream, FastH5ADLoader(stream) as atlas:
        indices = validate_qc_selection(atlas, qc)
        _write_normalized_atlas(
            atlas,
            indices,
            context.outputs["slim_atlas"],
            target_sum=context.config.target_sum,
            chunk_size=context.config.chunk_size,
        )
