"""Build a bounded-memory, selected-cell CP10K-log1p expression atlas."""

import hashlib
import json

import anndata as ad
import h5py
import numpy as np
from pandas import DataFrame
from pydantic import Field
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.fast_h5ad import FastH5ADLoader


class NormalizeConfig(BuildConfig):
    target_sum: float = Field(default=10_000.0, gt=0, allow_inf_nan=False)
    chunk_size: int = Field(default=2014, gt=0)
    obs_fields: tuple[str, ...] = (
        "gene",
        "gene_id",
        "gene_transcript",
        "sgID_AB",
        "mitopercent",
    )
    var_fields: tuple[str, ...] = ("gene_name",)


def _axis_digest(names: np.ndarray) -> str:
    return hashlib.sha256(
        json.dumps(names.tolist(), ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest()


def normalize_log1p(values: np.ndarray, target_sum: float) -> np.ndarray:
    """Normalize an owned expression chunk in place, using RICO's float32 arithmetic."""
    normalized = np.asarray(values, dtype=np.float32)
    if not np.isfinite(normalized).all() or (normalized < 0).any():
        raise ValueError("Raw counts must be finite and non-negative")
    totals = normalized.sum(axis=1, dtype=np.float64)
    if (totals <= 0).any():
        raise ValueError("Selected cells must have positive count totals")
    normalized *= (target_sum / totals).astype(np.float32)[:, None]
    np.log1p(normalized, out=normalized)
    return normalized


@build(config=NormalizeConfig)
def normalize_atlas(context: StageContext[NormalizeConfig]) -> None:
    config = context.config
    record = json.loads(context.input_file("cell_qc").read_text())
    indices = np.asarray(record["selected_indices"])
    with (
        context.input_file("atlas").open() as stream,
        FastH5ADLoader(None, stream) as atlas,
    ):
        if (
            record["source_cells"] != atlas.n_obs
            or indices.ndim != 1
            or indices.dtype.kind not in "iu"
            or indices.size == 0
            or indices.size != record["selected_cells"]
            or indices[0] < 0
            or indices[-1] >= atlas.n_obs
            or np.any(indices[1:] <= indices[:-1])
            or atlas.obs_names[indices].tolist() != record["selected_cell_ids"]
        ):
            raise ValueError("QC selection does not match the ordered raw cell axis")

        assert atlas.file is not None
        obs = ad.io.read_elem(atlas.file["obs"])
        var = ad.io.read_elem(atlas.file["var"])
        if not isinstance(obs, DataFrame) or not isinstance(var, DataFrame):
            raise TypeError("Raw atlas axes must be H5AD dataframes")
        if (
            obs.index.astype(str).tolist() != atlas.obs_names.tolist()
            or var.index.astype(str).tolist() != atlas.var_names.tolist()
        ):
            raise ValueError("Raw atlas annotation axes do not match expression axes")
        selected_obs = obs.iloc[indices].loc[:, list(config.obs_fields)].copy()
        selected_var = var.loc[:, list(config.var_fields)].copy()
        mito = np.asarray(obs["mitopercent"], dtype=np.float64)
        metadata = {
            "schema_version": 1,
            "expression_surface": "log1p_cp10k",
            "target_sum": config.target_sum,
            "source_cell_count": atlas.n_obs,
            "selected_cell_count": int(indices.size),
            "gene_count": atlas.n_vars,
            "selected_cell_ids_sha256": _axis_digest(atlas.obs_names[indices]),
            "gene_ids_sha256": _axis_digest(atlas.var_names),
            "source_mitopercent_above_20": int(np.count_nonzero(mito > 20)),
            "source_mitopercent_nonfinite": int(np.count_nonzero(~np.isfinite(mito))),
            "source_mitopercent_min": float(np.min(mito)),
            "source_mitopercent_max": float(np.max(mito)),
        }

        selected = np.zeros(atlas.n_obs, dtype=bool)
        selected[indices] = True
        with h5py.File(context.outputs["slim_atlas"], "w") as dest:
            dest.attrs.update({"encoding-type": "anndata", "encoding-version": "0.1.0"})
            ad.io.write_elem(dest, "obs", selected_obs)
            ad.io.write_elem(dest, "var", selected_var)
            ad.io.write_elem(dest, "uns", {"bami_slim_atlas": metadata})
            matrix = dest.create_dataset(
                "X", shape=(indices.size, atlas.n_vars), dtype=np.float32
            )
            matrix.attrs.update({"encoding-type": "array", "encoding-version": "0.2.0"})
            offset = 0
            for rows, values in atlas.iter_X_chunks(chunk_size=config.chunk_size):
                keep = selected[rows]
                if not keep.any():
                    continue
                if not keep.all():
                    values = values[keep]
                normalized = normalize_log1p(values, config.target_sum)
                stop = offset + normalized.shape[0]
                matrix[offset:stop, :] = normalized
                offset = stop
            if offset != indices.size:
                raise ValueError("Normalized row count differs from QC selection")
        print(json.dumps(metadata), flush=True)
