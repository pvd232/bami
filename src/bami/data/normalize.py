"""Normalize expression and certify the largest pre-log library-size deviation."""

from fractions import Fraction
from math import isfinite
from pathlib import Path

import h5py
import numpy as np
import pandas as pd
from anndata.io import read_elem, write_elem
from pydantic import Field, TypeAdapter
from viper.config import BuildConfig
from viper.metrics import metric
from viper.stages import StageContext, build

from bami.data.fast_h5ad import FastH5ADLoader
from bami.data.qc import CellQcSelection, validate_qc_selection
from bami.proofs import Normalize


@metric(specification=Normalize.scaling_error)
def scaling_error(upper: Fraction, lower: Fraction) -> Fraction:
    """Subtract the ordered endpoints of the worst pre-log deviation exactly."""
    return upper - lower


class NormalizeLog1p:
    """Track the extreme scaled library sums while transforming chunks in place."""

    def __init__(self, target_sum: float) -> None:
        if not isfinite(target_sum) or target_sum <= 0:
            raise ValueError("target sum is invalid")
        self.target = target_sum
        self.minimum = float("inf")
        self.maximum = float("-inf")

    def update(self, values: np.ndarray) -> None:
        """Scale the float32 chunk, observe row sums and apply log1p in place."""
        if not np.all(values >= 0) or not np.all(np.isfinite(values)):
            raise ValueError("invalid cell gene expression raw values")

        cell_lib: np.ndarray = np.sum(values, axis=1, dtype=np.float64, keepdims=True)
        if not np.all(cell_lib > 0):
            raise ValueError("invalid cell library")

        scale_factor = (self.target / cell_lib).astype(np.float32)
        np.multiply(scale_factor, values, out=values)
        # Measure rounding after float32 multiplication, before log1p.
        scaled = values.sum(axis=1, dtype=np.float64)
        if not np.all(np.isfinite(scaled)):
            raise ValueError("nonfinite scaled library")
        self.minimum = min(self.minimum, float(scaled.min()))
        self.maximum = max(self.maximum, float(scaled.max()))
        np.log1p(values, out=values)

    def error_endpoints(self) -> tuple[Fraction, Fraction]:
        """Select the farther extreme using the exact ratios of the stored floats."""
        if self.minimum > self.maximum:
            raise ValueError("normalization error requires a retained cell")
        lo, hi = Fraction(self.minimum), Fraction(self.maximum)
        target = Fraction(self.target)
        if target - lo >= hi - target:
            return target, lo
        return hi, target


class NormalizeConfig(BuildConfig):
    target_sum: float = Field(default=10_000.0, gt=0, allow_inf_nan=False)
    chunk_size: int = Field(default=2048, gt=0)


def _write_normalized_atlas(
    atlas: FastH5ADLoader,
    indices: np.ndarray,
    output_path: Path,
    normalization: NormalizeLog1p,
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

            normalization.update(selected)

            stop = written + selected.shape[0]
            expression[written:stop, :] = selected
            written = stop

        if written != indices.size:
            raise ValueError("normalized row count differs from QC selection")


@build(config=NormalizeConfig)
def normalize_atlas(context: StageContext[NormalizeConfig]) -> None:
    """Write selected cells and evaluate the worst observed pre-log difference."""
    qc = TypeAdapter(CellQcSelection).validate_json(
        context.input_file("cell_qc").read_text()
    )
    with context.input_file("atlas").open() as stream, FastH5ADLoader(stream) as atlas:
        indices = validate_qc_selection(atlas, qc)
        if not indices.size:
            raise ValueError("normalization error requires a retained cell")
        normalization = NormalizeLog1p(context.config.target_sum)
        _write_normalized_atlas(
            atlas,
            indices,
            context.outputs["slim_atlas"],
            normalization,
            chunk_size=context.config.chunk_size,
        )
    context.evaluate(
        scaling_error, *normalization.error_endpoints(), require_certified=True
    )
