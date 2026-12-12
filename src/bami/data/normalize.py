"""Gene expression normalization"""

import json
from math import isfinite

import h5py
import numpy as np
import pandas as pd
from anndata.io import read_elem, write_elem
from pydantic import Field
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.fast_h5ad import FastH5ADLoader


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


@build(config=NormalizeConfig)
def normalize_atlas(
    context: StageContext[NormalizeConfig],
) -> None:
    record = json.loads(context.input_file("cell_qc").read_text())
    indices = np.asarray(record["qc_cell_indices"], dtype=np.int32)
    with (
        context.input_file("atlas").open() as stream,
        FastH5ADLoader(None, stream) as atlas,
    ):
        assert record["source_cell_count"] == atlas.n_obs
        assert record["qc_cell_count"] == indices.size
        assert record["qc_cell_ids"] == atlas.obs_names[indices].tolist()

        qc_mask = np.zeros(atlas.n_obs, dtype=bool)
        qc_mask[indices] = True
        assert atlas.file is not None

        obs_raw = read_elem(atlas.file["obs"])
        if not isinstance(obs_raw, pd.DataFrame):
            raise TypeError("obs should be pd.DataFrame")

        obs = obs_raw.iloc[indices].copy()
        var = read_elem(atlas.file["var"])

        with h5py.File(context.outputs["slim_atlas"], "w") as destination:
            destination.attrs.update(
                {
                    "encoding-type": "anndata",
                    "encoding-version": "0.1.0",
                }
            )

            write_elem(destination, "obs", obs)
            write_elem(destination, "var", var)

            expression = destination.create_dataset(
                "X",
                shape=(indices.size, atlas.n_vars),
                dtype=np.float32,
                chunks=True,
            )
            expression.attrs.update(
                {
                    "encoding-type": "array",
                    "encoding-version": "0.2.0",
                }
            )
            written = 0

            for rows, values in atlas.iter_X_chunks(
                chunk_size=context.config.chunk_size
            ):
                selected = values[qc_mask[rows]]
                if selected.shape[0] == 0:
                    continue

                normalize_log1p(
                    selected,
                    target_sum=context.config.target_sum,
                )

                stop = written + selected.shape[0]
                expression[written:stop, :] = selected
                written = stop

            assert written == indices.size

