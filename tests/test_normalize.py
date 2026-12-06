import hashlib
import json
from dataclasses import replace

import anndata as ad
import numpy as np
import pandas as pd
import pytest
from viper.artifact_values import FileObject
from viper.references import FileIdentity
from viper.stages import StageContext

from bami.data.fast_h5ad import FastH5ADLoader
from bami.data.normalize import NormalizeConfig, normalize_atlas, normalize_log1p


@pytest.mark.parametrize("chunk_size", [2, 5])
def test_normalized_atlas(tmp_path, chunk_size):
    counts = np.array(
        [[1, 0, 3], [0, 2, 2], [6, 1, 0], [1, 1, 1], [9, 0, 4]], dtype=np.float32
    )
    cell_ids = ["c0", "c1", "c2", "c3", "c4"]
    gene_ids = ["g0", "g1", "g2"]
    obs = pd.DataFrame(
        {
            "gene": ["non-targeting", "A", "A", "B", "B"],
            "gene_id": ["nt", "g0", "g0", "g1", "g1"],
            "gene_transcript": ["nt", "t0", "t0", "t1", "t1"],
            "sgID_AB": ["a", "b", "b", "c", "c"],
            "mitopercent": [0.1, 2.0, 21.0, 3.0, 5.0],
            "unused": [0, 1, 2, 3, 4],
        },
        index=cell_ids,
    )
    var = pd.DataFrame(
        {"gene_name": ["A", "B", "C"], "unused": [0, 1, 2]}, index=gene_ids
    )
    raw = tmp_path / "raw.h5ad"
    ad.AnnData(X=counts, obs=obs, var=var).write_h5ad(raw)
    qc = tmp_path / "qc.json"
    indices = [0, 2, 4]
    qc.write_text(
        json.dumps(
            {
                "source_cells": 5,
                "selected_cells": 3,
                "selected_indices": indices,
                "selected_cell_ids": [cell_ids[i] for i in indices],
            }
        )
    )

    def file_object(path):
        payload = path.read_bytes()
        return FileObject(
            FileIdentity(
                sha256=hashlib.sha256(payload).hexdigest(), bytes=len(payload)
            ),
            lambda: path.open("rb"),
        )

    dest = tmp_path / "slim.h5ad"
    ctx = StageContext(
        config=NormalizeConfig(chunk_size=chunk_size),
        inputs={"atlas": file_object(raw), "cell_qc": file_object(qc)},
        outputs={"slim_atlas": dest},
        metrics={},
        numpy_generators={},
    )
    normalize_atlas(ctx)
    expected = counts[indices].copy()
    expected *= (10_000.0 / expected.sum(axis=1, dtype=np.float64)).astype(np.float32)[
        :, None
    ]
    np.log1p(expected, out=expected)
    result = ad.read_h5ad(dest)
    np.testing.assert_array_equal(result.X, expected)
    assert result.X.dtype == np.float32
    assert result.obs_names.tolist() == [cell_ids[i] for i in indices]
    assert result.var_names.tolist() == gene_ids
    assert tuple(result.obs.columns) == ctx.config.obs_fields
    assert tuple(result.var.columns) == ctx.config.var_fields
    assert result.obs["mitopercent"].tolist() == [0.1, 21.0, 5.0]
    assert result.uns["bami_slim_atlas"]["source_mitopercent_above_20"] == 1
    with FastH5ADLoader(dest, None) as atlas:
        np.testing.assert_array_equal(atlas.read_X_rows_cols(), expected)

    record = json.loads(qc.read_text())
    record["selected_cell_ids"][0] = "wrong-cell"
    qc.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="ordered raw cell axis"):
        normalize_atlas(
            replace(ctx, inputs={"atlas": file_object(raw), "cell_qc": file_object(qc)})
        )


@pytest.mark.parametrize("values", [[[0, 0]], [[-1, 3]], [[np.nan, 1]], [[np.inf, 1]]])
def test_invalid_counts(values):
    with pytest.raises(ValueError):
        normalize_log1p(np.asarray(values, dtype=np.float32), 10_000.0)
