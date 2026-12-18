"""Select cells and report control-based quality metrics ."""

import json
from fractions import Fraction
from typing import TypedDict

import numpy as np
from pydantic import Field
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.atlas import control_mask
from bami.data.fast_h5ad import FastH5ADLoader
from bami.diagnostics.cell_retention import cell_retention


class CellQcConfig(BuildConfig):
    median_absolute_deviations: float = Field(default=5.0, gt=0)
    chunk_size: int = Field(default=2048, gt=0)


class CellQcSelection(TypedDict):
    """QC fields identifying retained cells in the original atlas ."""

    source_cell_count: int
    qc_cell_count: int
    qc_cell_indices: list[int]
    qc_cell_ids: list[str]


def validate_qc_selection(
    atlas: FastH5ADLoader,
    qc: CellQcSelection,
) -> np.ndarray:
    """Return ordered int32 rows, raising ValueError for invalid QC mappings ."""
    rows = np.asarray(qc["qc_cell_indices"], dtype=np.int32)

    if qc["source_cell_count"] != atlas.n_obs:
        raise ValueError("QC and atlas cell counts differ")
    if qc["qc_cell_count"] != rows.size:
        raise ValueError("QC row count is inconsistent")
    if np.any(rows < 0) or np.any(rows >= atlas.n_obs):
        raise ValueError("QC row indices exceed the atlas bounds")
    if np.any(rows[1:] <= rows[:-1]):
        raise ValueError("QC row indices must be unique and increasing")
    if np.array_equal(atlas.obs_names[rows], qc["qc_cell_ids"]) is False:
        raise ValueError("QC cell identities differ from the atlas")

    return rows


def _compute_cell_metrics(
    atlas: FastH5ADLoader,
    chunk_size: int,
) -> dict[str, np.ndarray]:
    """Compute library size, gene detection, and concentration per atlas row ."""
    total_cnt = np.empty(atlas.n_obs, dtype=np.float64)
    detected_genes = np.empty(atlas.n_obs, dtype=np.float64)
    top20_percent = np.empty(atlas.n_obs, dtype=np.float64)

    for rows, vals in atlas.iter_X_chunks(chunk_size=chunk_size):
        totals = vals.sum(axis=1, dtype=np.float64)
        if (totals <= 0).any():
            raise ValueError("Cells must have positive count totals")

        total_cnt[rows] = totals
        detected_genes[rows] = np.count_nonzero(vals, axis=1)

        top = min(20, vals.shape[1])
        vals.partition(vals.shape[1] - top, axis=1)
        top_counts = vals[:, -top:]
        top20_percent[rows] = top_counts.sum(axis=1, dtype=np.float64) / totals * 100.0

    return {
        "log1p_library": np.log1p(total_cnt),
        "log1p_detected_genes": np.log1p(detected_genes),
        "top20_count_percent": top20_percent,
    }


def _qc_decisions(
    metrics: dict[str, np.ndarray],
    controls: np.ndarray,
    median_absolute_deviations: float,
) -> tuple[np.ndarray, dict[str, dict[str, float]]]:
    """Test each cell against bounds estimated from the controls."""
    if np.count_nonzero(controls) == 0:
        raise ValueError("QC requires control cells")

    qc_mask = np.ones(controls.shape, dtype=bool)
    bounds: dict[str, dict[str, float]] = {}

    for name, vals in metrics.items():
        control_vals = vals[controls]
        median = float(np.median(control_vals))
        mad = float(np.median(np.abs(control_vals - median)))
        width = median_absolute_deviations * mad
        lower, upper = median - width, median + width

        bounds[name] = {
            "median": median,
            "mad": mad,
            "lower": lower,
            "upper": upper,
        }
        qc_mask &= (vals >= lower) & (vals <= upper)

    return qc_mask, bounds


def _summarize_qc(
    metrics: dict[str, np.ndarray],
    controls: np.ndarray,
    bounds: dict[str, dict[str, float]],
) -> tuple[
    dict[str, dict[str, dict[str, int | float | list[float]]]],
    dict[int, dict[str, float]],
]:
    """Summarize both groups and their hypothetical retention at each MAD cutoff ."""
    statistics: dict[str, dict[str, dict[str, int | float | list[float]]]] = {}

    for name, vals in metrics.items():
        statistics[name] = {}

        for group, mask in (
            ("control", controls),
            ("perturbed", ~controls),
        ):
            x = vals[mask]
            statistics[name][group] = {
                "count": x.size,
                "mean": float(x.mean()),
                "std": float(x.std()),
                "quantiles": np.quantile(x, [0.01, 0.25, 0.50, 0.75, 0.99]).tolist(),
            }

    sensitivity: dict[int, dict[str, float]] = {}

    for k in (3, 4, 5, 6, 7):
        accepted = np.ones(controls.shape, dtype=bool)

        for name, vals in metrics.items():
            median = bounds[name]["median"]
            mad = bounds[name]["mad"]
            accepted &= np.abs(vals - median) <= k * mad

        sensitivity[k] = {
            "control_retention": float(accepted[controls].mean()),
            "perturbed_retention": float(accepted[~controls].mean()),
        }

    return statistics, sensitivity


@build(config=CellQcConfig)
def select_cells(context: StageContext[CellQcConfig]) -> None:
    """Write retained cell identities, selection bounds, and QC diagnostics ."""
    with (
        context.input_file("atlas").open() as stream,
        FastH5ADLoader(stream) as atlas,
    ):
        metrics = _compute_cell_metrics(atlas, context.config.chunk_size)
        controls = control_mask(atlas)
        passes_qc, bounds = _qc_decisions(
            metrics,
            controls,
            context.config.median_absolute_deviations,
        )
        # Keep the QC decision separate from the policy that retains noncontrols.
        retention = context.metrics[cell_retention].evaluate(
            controls, passes_qc, require_certified=True
        )
        rows = np.flatnonzero((~controls) | passes_qc)
        if retention.exact("retention") != Fraction(rows.size, atlas.n_obs):
            raise ValueError("certified retention differs from selected cell count")
        statistics, sensitivity = _summarize_qc(metrics, controls, bounds)

        record = {
            "source_cell_count": atlas.n_obs,
            "qc_cell_count": rows.size,
            "qc_cell_indices": rows.tolist(),
            "qc_cell_ids": atlas.obs_names[rows].tolist(),
            "bounds": bounds,
            "statistics": statistics,
            "sensitivity": sensitivity,
            "median_absolute_deviations": context.config.median_absolute_deviations,
        }
        context.outputs["cell_qc"].write_text(
            json.dumps(record, indent=2, allow_nan=False)
        )
