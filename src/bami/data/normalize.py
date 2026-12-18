"""Gene expression normalization"""

from math import isfinite
from pathlib import Path

import h5py
import numpy as np
import pandas as pd
from anndata.io import read_elem, write_elem
from pydantic import Field, TypeAdapter
from viper.config import BuildConfig
from viper.metrics import MetricHandle, StatefulMetric, metric
from viper.stages import StageContext, build

from bami.data.fast_h5ad import FastH5ADLoader
from bami.data.qc import CellQcSelection, validate_qc_selection


@metric(metric_id="normalize_log1p")
class NormalizeLog1p(StatefulMetric):
    """Normalize each retained cell and measure the largest pre-log scaling error."""

    def __init__(self) -> None:
        self.max_error = 0.0
        self.cells = 0

    def update(self, values: np.ndarray, target_sum: float) -> None:
        """Transform the writable float32 chunk that will be written to X."""
        if not isfinite(target_sum) or not (target_sum > 0):
            raise ValueError("target sum is invalid")
        if not np.all(values >= 0) or not np.all(np.isfinite(values)):
            raise ValueError("invalid cell gene expression raw values")

        cell_lib: np.ndarray = np.sum(values, axis=1, dtype=np.float64, keepdims=True)
        if not np.all(cell_lib > 0):
            raise ValueError("invalid cell library")

        scale_factor = (target_sum / cell_lib).astype(np.float32)
        np.multiply(scale_factor, values, out=values)
        # Measure rounding after float32 multiplication, before log1p.
        scaled = values.sum(axis=1, dtype=np.float64)
        error = float(np.max(np.abs(scaled - target_sum)))
        if not isfinite(error):
            raise ValueError("nonfinite scaled library")
        self.max_error = max(self.max_error, error)
        self.cells += len(values)
        np.log1p(values, out=values)

    def compute(self) -> float:
        """Return the worst absolute library-size error across the atlas."""
        if not self.cells:
            raise ValueError("normalization error requires a retained cell")
        return self.max_error


class NormalizeConfig(BuildConfig):
    target_sum: float = Field(default=10_000.0, gt=0, allow_inf_nan=False)
    chunk_size: int = Field(default=2048, gt=0)


def _write_normalized_atlas(
    atlas: FastH5ADLoader,
    indices: np.ndarray,
    output_path: Path,
    normalization: MetricHandle,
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

        for rows, values in atlas.iter_X_chunks(chunk_size=chunk_size):
            selected = values[qc_mask[rows]]
            if selected.shape[0] == 0:
                continue

            normalization.update(selected, target_sum)

            stop = written + selected.shape[0]
            expression[written:stop, :] = selected
            written = stop

        if written != indices.size:
            raise ValueError("normalized row count differs from QC selection")
        if written:
            normalization.evaluate()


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
            context.metrics[NormalizeLog1p],
            target_sum=context.config.target_sum,
            chunk_size=context.config.chunk_size,
        )
