import json

import numpy as np
from pydantic import Field
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.fast_h5ad import FastH5ADLoader


class CellQcConfig(BuildConfig):
    median_absolute_deviations: float = Field(default=5.0, gt=0)
    chunk_size: int = Field(default=2014, gt=0)


@build(config=CellQcConfig)
def select_cells(context: StageContext[CellQcConfig]) -> None:
    with (
        context.input_file("atlas").open() as stream,
        FastH5ADLoader(None, stream) as atlas,
    ):
        total_cnt = np.empty(atlas.n_obs, dtype=np.float64)
        detected_genes = np.empty(atlas.n_obs, dtype=np.float64)
        top20_percent = np.empty(atlas.n_obs, dtype=np.float64)

        for rows, vals in atlas.iter_X_chunks(chunk_size=context.config.chunk_size):
            totals = vals.sum(axis=1, dtype=np.float64)

            if (totals <= 0).any():
                raise ValueError("Cells must have positive count totals")

            total_cnt[rows] = totals
            detected_genes[rows] = np.count_nonzero(vals, axis=1)

            top = min(20, vals.shape[1])
            vals.partition(vals.shape[1] - top, axis=1)
            top_counts = vals[:, -top:]

            top20_percent[rows] = (
                top_counts.sum(axis=1, dtype=np.float64) / totals * 100.0
            )

        metrics = {
            "log1p_library": np.log1p(total_cnt),
            "log1p_detected_genes": np.log1p(detected_genes),
            "top20_count_percent": top20_percent,
        }
        controls = atlas.read_obs_column("gene") == "non-targeting"
        if not controls.any():
            raise ValueError("No control cells found")

        selected = np.ones(controls.shape, dtype=bool)
        bounds = {}

        for name, vals in metrics.items():
            control_vals = vals[controls]

            median = float(np.median(control_vals))
            mad = float(np.median(np.abs(control_vals - median)))

            width = context.config.median_absolute_deviations * mad

            lower, upper = median - width, median + width
            bounds[name] = {
                "median": median,
                "mad": mad,
                "lower": lower,
                "upper": upper,
            }

            selected[controls] &= (control_vals >= lower) & (control_vals <= upper)

        selected_indices = np.flatnonzero(selected)
        statistics: dict[str, dict[str, dict[str, int | float | list[float]]]] = {}

        for name, vals in metrics.items():
            statistics[name] = {}

            for group, mask in (
                ("control", controls),
                ("perturbed", ~controls),
            ):
                x = vals[mask]

                statistics[name][group] = {
                    "count": int(x.size),
                    "mean": float(x.mean()),
                    "std": float(x.std()),
                    "quantiles": np.quantile(
                        x, [0.01, 0.25, 0.50, 0.75, 0.99]
                    ).tolist(),
                }
        sensitivity = {}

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

        record = {
            "source_cells": atlas.n_obs,
            "selected_cells": int(selected.sum()),
            "selected_indices": selected_indices.tolist(),
            "selected_cell_ids": atlas.obs_names[selected_indices].tolist(),
            "bounds": bounds,
            "statistics": statistics,
            "sensitivity": sensitivity,
            "median_absolute_deviations": context.config.median_absolute_deviations,
        }


        context.outputs["cell_qc"].write_text(json.dumps(record, indent=2, allow_nan=False))
