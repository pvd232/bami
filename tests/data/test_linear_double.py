"""Check the shared training input and the binary32 centering boundary."""

from unittest.mock import Mock

import numpy as np
import pytest
import torch

from bami import pipeline
from bami.data import control_candidates


def test_all_fits_read_only_the_training_panel(monkeypatch):
    monkeypatch.setattr(pipeline, "annotation_stages", lambda atlas: ())
    stages = pipeline.preparation().variants["shared"].stages
    assert set(stages) == {
        "download_k562", "select_cells", "normalize_atlas", "prepare_cnmf_expression"
    }
    resolve = Mock(return_value=stages["prepare_cnmf_expression"].outputs["train"])
    monkeypatch.setattr(pipeline, "artifact", resolve)
    variants = pipeline.control_programs("prepared").variants
    resolve.assert_called_once_with("prepared", "train", stage="prepare_cnmf_expression")
    assert set(variants) == {"nb10_full", "linear_double", "poisson_clip"}
    for name, variant in variants.items():
        assert set(variant.stages[f"fit_{name}"].spec.inputs) == {"train"}


@pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA exact reduction")
def test_training_mean_rounds_once(monkeypatch):
    # Outer columns hit exact midpoints with opposite even neighbors. In the
    # middle column a contribution too small for a binary64 sum breaks the tie.
    step = 2**-22
    scaled = torch.tensor(
        [[2, 2, 2], [2 + step, 2 + step, 2 + 3 * step], [0, 2**-60, 0], [0, 0, 0]],
        device="cuda", dtype=torch.float32,
    )
    sd = scaled.new_tensor([1, 2, 3])
    monkeypatch.setattr(control_candidates, "transform_expression", lambda *_: (scaled, sd))
    residual, params = control_candidates.linear_residuals(scaled, scaled.new_ones(4))
    expected = scaled.new_tensor([1, 1 + 2**-23, 1 + step])
    np.testing.assert_array_equal(params["intercept"], expected.cpu().numpy())
    np.testing.assert_array_equal(params["training_sd"], sd.cpu().numpy())
    assert torch.equal(residual, scaled - expected)
