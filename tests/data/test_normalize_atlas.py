"""Exercise normalized output bytes and the certified pre-log error."""

import json
from fractions import Fraction
from pathlib import Path
from unittest.mock import Mock

import anndata as ad
import numpy as np
import pandas as pd
import pytest
from scipy.sparse import csr_matrix
from viper import _metric_records
from viper.artifact_values import Readable
from viper.metrics import MeasurementSink, MetricHandle, _MetricInputs
from viper.stages import StageContext

from bami.data.fast_h5ad import FastH5ADLoader
from bami.data.normalize import (
    NormalizeConfig,
    NormalizeLog1p,
    normalize_atlas,
    scaling_error,
)

RAW = np.array(
    [
        [1, 3, 0],
        [2, 0, 2],
        [0, 0, 0],  # Rejected: these two rows form an empty QC chunk.
        [0, 0, 0],
        [0, 1, 1],
        [1, 1, 2],
        [6, 0, 2],  # Partial final chunk when chunk_size=2.
    ],
    dtype=np.float32,
)
KEEP = [0, 4, 5, 6]

OBS = pd.DataFrame(
    {
        "condition": pd.Categorical(
            ["ctrl", "a", "b", "b", "ctrl", "a", "a"],
            categories=pd.Index(["ctrl", "a", "b"], dtype=object),
        )
    },
    index=pd.Index([f"cell_{i}" for i in range(7)], dtype=object),
)
VAR = pd.DataFrame(
    {"feature_number": [20, 10, 30]},
    index=pd.Index(["gB", "gA", "gC"], dtype=object),
)

# Hand-calculated normalized counts (target_sum=100), followed by log1p.
EXPECTED = np.log1p(
    np.array(
        [[25, 75, 0], [0, 50, 50], [25, 25, 50], [75, 0, 25]],
        dtype=np.float32,
    )
)
QC_RECORD = {
    "source_cell_count": 7,
    "qc_cell_count": 4,
    "qc_cell_indices": KEEP,
    "qc_cell_ids": OBS.index[KEEP].tolist(),
}


def _input(path: Path) -> Readable:
    """Supply the same read methods offered by the stage context."""
    reader = Mock(spec=Readable)
    reader.open.side_effect = lambda: path.open("rb")
    reader.read_text.side_effect = path.read_text
    reader.read_bytes.side_effect = path.read_bytes
    return reader


def _make_context(
    source: Path, qc_path: Path, output: Path, chunk_size: int
) -> StageContext[NormalizeConfig]:
    sink = MeasurementSink(
        output.with_suffix(".jsonl"),
        run_id="01JABCDEFGHJKMNPQRSTVWXYZ0",
        attempt_id=1,
        stage_id="normalize_atlas",
        metric_id="scaling_error",
    )
    return StageContext(
        config=NormalizeConfig(target_sum=100, chunk_size=chunk_size),
        inputs={
            "atlas": _input(source),
            "cell_qc": _input(qc_path),
        },
        outputs={"slim_atlas": output},
        metrics={
            scaling_error: MetricHandle(scaling_error, sink, _MetricInputs(None))
        },
        numpy_generators={},
    )


@pytest.mark.parametrize("storage", ["dense", "csr"])
@pytest.mark.parametrize("chunk_size", [2, 2048])
def test_normalize_atlas(tmp_path: Path, storage: str, chunk_size: int) -> None:
    matrix = RAW if storage == "dense" else csr_matrix(RAW)
    source = tmp_path / f"{storage}.h5ad"
    qc_path = tmp_path / "cell_qc.json"
    output = tmp_path / f"{storage}_{chunk_size}_normalized.h5ad"

    ad.AnnData(X=matrix, obs=OBS.copy(), var=VAR.copy()).write_h5ad(source)
    qc_path.write_text(json.dumps(QC_RECORD))

    with _metric_records.stage_results(tmp_path):
        normalize_atlas(_make_context(source, qc_path, output, chunk_size))
    lines = output.with_suffix(".jsonl").read_text().splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["fields"] == [["value", 0]]

    result = ad.read_h5ad(output)
    assert result.shape == (4, 3)
    assert isinstance(result.X, np.ndarray)
    assert result.X.dtype == np.dtype("float32")
    np.testing.assert_array_equal(result.X, EXPECTED, strict=True)
    assert isinstance(result.obs, pd.DataFrame)
    assert isinstance(result.var, pd.DataFrame)
    pd.testing.assert_frame_equal(result.obs, OBS.iloc[KEEP])
    pd.testing.assert_frame_equal(result.var, VAR)

    with output.open("rb") as stream, FastH5ADLoader(stream) as reader:
        np.testing.assert_array_equal(reader.obs_names, OBS.index[KEEP].to_numpy())
        np.testing.assert_array_equal(reader.var_names, VAR.index.to_numpy())
        np.testing.assert_allclose(
            reader.read_X_rows_cols(), EXPECTED, rtol=1e-6, atol=1e-7
        )

        np.testing.assert_array_equal(
            reader.read_X_rows_cols(row_idx=[3, 0, 3], col_idx=[2, 1]),
            result.X[[3, 0, 3]][:, [2, 1]],
        )


def test_empty_selection_rejects_undefined_error(tmp_path: Path) -> None:
    source = tmp_path / "raw.h5ad"
    selection = tmp_path / "selection.json"
    output = tmp_path / "empty.h5ad"
    ad.AnnData(X=RAW, obs=OBS.copy(), var=VAR.copy()).write_h5ad(source)
    selection.write_text(
        json.dumps(
            {**QC_RECORD, "qc_cell_count": 0, "qc_cell_indices": [], "qc_cell_ids": []}
        )
    )

    with pytest.raises(ValueError, match="requires a retained cell"):
        normalize_atlas(_make_context(source, selection, output, chunk_size=2))
    assert not output.exists()
    assert not output.with_suffix(".jsonl").exists()


def test_max_error_before_log_is_preserved_across_chunks() -> None:
    metric = NormalizeLog1p(100.0)
    first = np.array([[1, 2]], dtype=np.float32)
    metric.update(first)
    metric.update(np.array([[1, 3]], dtype=np.float32))
    assert scaling_error(*metric.error_endpoints()) == Fraction(1, 2**18)
    np.testing.assert_array_equal(
        first, np.log1p(np.array([[100 / 3, 200 / 3]], dtype=np.float32))
    )


@pytest.mark.parametrize("row", [[0, 0], [1, -1], [1, np.inf], [1, np.nan]])
def test_invalid_counts(row: list[float]) -> None:
    with pytest.raises(ValueError, match="invalid cell"):
        NormalizeLog1p(100.0).update(np.array([row], dtype=np.float32))

@pytest.mark.parametrize("lo,hi", [(97, 101), (99, 103), (99, 101), (96, 97), (101, 102)])
def test_extreme_selection(lo: int, hi: int) -> None:
    """Either side of the target can determine the maximum, including ties."""
    transform = NormalizeLog1p(100.0)
    transform.minimum, transform.maximum = float(lo), float(hi)
    upper, lower = transform.error_endpoints()
    assert upper >= lower
    assert scaling_error(upper, lower) == max(abs(x - 100) for x in (lo, hi))
