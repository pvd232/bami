"""Select cells and report control-based quality metrics ."""

import hashlib
import json
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import TypedDict

import numpy as np
from pydantic import Field
from viper import _metric_records, ontology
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

def _cell_columns(
    atlas: FastH5ADLoader,
    chunk_size: int,
) -> tuple[dict[str, np.ndarray], str]:
    """Compute library size, gene detection, and concentration per atlas row ."""
    total_cnt = np.empty(atlas.n_obs, dtype=np.float64)
    detected_genes = np.empty(atlas.n_obs, dtype=np.float64)
    top20_percent = np.empty(atlas.n_obs, dtype=np.float64)

    digest = hashlib.sha256()
    for rows, vals in atlas.iter_X_chunks(chunk_size=chunk_size):
        # Hash decoded counts in original gene order before partition.
        digest.update(np.ascontiguousarray(vals, dtype="<f4"))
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
    }, digest.hexdigest()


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


@dataclass(frozen=True, slots=True)
class QcResult:
    """One QC occurrence, with read-only masks in the original cell order."""

    ref: ontology.ArtifactRef
    is_control: np.ndarray
    passes_qc: np.ndarray
    selection: str


def qc(atlas: FastH5ADLoader, config: CellQcConfig) -> QcResult:
    """Compute the global control bounds, cell decisions and selection together."""
    metrics, digest = _cell_columns(atlas, config.chunk_size)
    controls = control_mask(atlas)
    passed, bounds = _qc_decisions(metrics, controls, config.median_absolute_deviations)
    rows = np.flatnonzero((~controls) | passed)
    statistics, sensitivity = _summarize_qc(metrics, controls, bounds)
    record = {
        "source_cell_count": atlas.n_obs,
        "qc_cell_count": rows.size,
        "qc_cell_indices": rows.tolist(),
        "qc_cell_ids": atlas.obs_names[rows].tolist(),
        "bounds": bounds,
        "statistics": statistics,
        "sensitivity": sensitivity,
        "median_absolute_deviations": config.median_absolute_deviations,
    }
    selection = json.dumps(record, indent=2, allow_nan=False).encode()
    ids = hashlib.sha256(json.dumps(atlas.obs_names.tolist()).encode()).hexdigest()
    source = json.dumps([atlas.n_obs, atlas.n_vars, digest, ids]).encode()
    # Use VIPER's existing stage transaction. The masks share the exact wire
    # representation used by the Boolean-rate compiler.
    with _metric_records._records(write=True) as store:

        def save(fmt: str, content: bytes) -> ontology.ArtifactRef:
            return store.publish(ontology.Data(format=fmt, content=content))

        control = save("viper/boolean-column/1", controls.astype(np.uint8).tobytes())
        producer = store.begin_call(
            "diagnostic",
            hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            (
                ("atlas", save("bami/atlas-f32le-sha256/1", source)),
                ("is_control", control),
                ("config", save("bami/qc-config/1", config.model_dump_json().encode())),
            ),
            ("is_control", "passes_qc", "selection"),
        )
        ref = store.complete(
            ontology.ReferenceResult(
                producer=producer,
                fields=(
                    ("is_control", control),
                    (
                        "passes_qc",
                        save(
                            "viper/boolean-column/1", passed.astype(np.uint8).tobytes()
                        ),
                    ),
                    ("selection", save("bami/cell-qc-json/1", selection)),
                ),
            )
        )
    return load_qc(ref)


def load_qc(ref: ontology.ArtifactRef) -> QcResult:
    """Read the original fields without rerunning selection."""
    with _metric_records._records() as store:
        result = store.read(ref, ontology.ReferenceResult)

        def content(key: str, fmt: str) -> bytes:
            data = store.read(dict(result.fields)[key], ontology.Data)
            if data.format != fmt:
                raise ValueError("unexpected QC field encoding")
            return data.content

        return QcResult(
            ref,
            np.frombuffer(content("is_control", "viper/boolean-column/1"), np.bool_),
            np.frombuffer(content("passes_qc", "viper/boolean-column/1"), np.bool_),
            content("selection", "bami/cell-qc-json/1").decode(),
        )


def _bind_retention(result: QcResult, retention: ontology.MetricResult) -> None:
    """Link the exact QC occurrence after checking both ordered metric inputs."""
    with _metric_records._records(write=True) as store:
        call = store.read(retention.producer, ontology.Application)
        selected = tuple(
            (key, result.ref.select(key)) for key in ("is_control", "passes_qc")
        )
        if call.arguments[:2] != tuple((k, store.resolve(v)) for k, v in selected):
            raise ValueError("retention inputs differ from the QC masks")
        producer = store.begin_call(
            "diagnostic",
            hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            (*selected, ("retention", retention.ref)),
            ("qc", "retention"),
            owner="bami/qc-retention/" + retention.ref.digest,
        )
        store.complete(
            ontology.ReferenceResult(
                producer=producer,
                fields=(("qc", result.ref), ("retention", retention.ref)),
            )
        )


def qc_for_retention(ref: ontology.ArtifactRef) -> QcResult:
    """Recover the exact QC occurrence associated with a retention citation."""
    with _metric_records._records() as store:
        assignment = store.lookup("assignment", "bami/qc-retention/" + ref.digest)
        if assignment is None:
            raise ValueError("missing QC provenance")
        link = store.lookup("result", assignment.digest)
        if link is None or store.resolve(link.select("retention")) != ref:
            raise ValueError("different retention occurrence")
        source = store.resolve(link.select("qc"))
    return load_qc(source)


@build(config=CellQcConfig)
def select_cells(context: StageContext[CellQcConfig]) -> None:
    """Measure retention on the published QC masks and write the existing JSON."""
    with context.input_file("atlas").open() as stream, FastH5ADLoader(stream) as atlas:
        result = qc(atlas, context.config)
    retention = context.metrics[cell_retention].evaluate(
        result.is_control, result.passes_qc, require_certified=True
    )
    record = json.loads(result.selection)
    if retention.exact("retention") != Fraction(
        record["qc_cell_count"], record["source_cell_count"]
    ):
        raise ValueError("certified retention differs from selected cell count")
    _bind_retention(result, retention)
    context.outputs["cell_qc"].write_text(result.selection)
