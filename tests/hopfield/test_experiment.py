"""Tiny independent cohort, training and leakage checks, without production I/O."""

import h5py
import numpy as np
import pytest
import torch

from bami import pipeline
from bami.hopfield.cohort import membership
from bami.hopfield.project import Arm, pinned_run, project_rows, transform
from bami.hopfield.response import dictionary, transport, whiten
from bami.hopfield.retrieval import family, optimize, scores
from scripts.hopfield.replay import check
from scripts.hopfield.run import SOURCES, study


def test_membership_restoration_and_split_integrity():
    catalog = [{"perturbation_symbol": s, "hgnc_id": "g" + s} for s in "abc"]
    splits = bytes([0, 1, 2])
    ids = np.array(list("01234"))
    labels = ["non-targeting", "a", "b", "c", "non-targeting"]
    args = (ids, ids[[3, 0, 2]], labels, catalog)
    rows, codes, n, genes = membership(*args, splits)
    assert (list(rows), list(codes), n, genes) == (
        [0, 2, 1],
        [0, 2, 1],
        2,
        ["ga", "gb"],
    )
    with pytest.raises(ValueError):
        membership(*args, bytes([0, 1, 3]))
    with pytest.raises(ValueError):
        membership(ids, ids[[0, 0]], labels, catalog, splits)


def test_model_rows_follow_catalog_within_each_split():
    catalog = [{"perturbation_symbol": s, "hgnc_id": "g" + s} for s in "abcde"]
    ids = np.arange(6)
    labels = ["non-targeting", *"edcba"]
    rows, codes, _, genes = membership(
        ids, ids, labels, catalog, bytes([1, 0, 2, 1, 0])
    )
    assert genes == ["gb", "ge", "ga", "gd"]
    assert rows.tolist() == [0, 1, 2, 4, 5]
    assert codes.tolist() == [0, 2, 4, 1, 3]
    with pytest.raises(ValueError, match="partition vector"):
        membership(ids, ids, labels, catalog, bytes([1, 0, 2, 1]))


def test_channel_order_and_control_only_whitening():
    counts = np.array([[0, 4]], "f4")
    lib = np.array([10000.0])
    p = {
        "training_sd": np.ones(2),
        "intercept": np.ones(2),
        "rates": np.full(2, 1e-4),
        "poisson_rates": np.full(2, 1e-4),
    }
    np.testing.assert_array_equal(
        transform("linear_double", counts, lib, p), [[0, 3, 2, 0]]
    )
    np.testing.assert_allclose(
        transform("nb10_full", counts, lib, p), np.array([[0, 3, 1, 0]]) / np.sqrt(1.1)
    )
    np.testing.assert_array_equal(transform("poisson_clip", counts, lib, p), [[0, 3]])
    z, mean, _ = whiten(
        np.array([[0.0], [2.0], [999.0]]), np.array([True, True, False])
    )
    assert mean.item() == 1.0
    q = torch.tensor(z)
    weights, _, _ = transport(q[2:], q[:2])
    torch.testing.assert_close(weights.sum(1), torch.ones(1, dtype=q.dtype))


def test_family_loo_and_tune_isolation():
    rng = np.random.default_rng(42)
    x = rng.normal(size=(12, 6))
    y = rng.normal(size=(9, 3))
    before, _ = family(x, y)
    y[0] += 100
    after, _ = family(x, y)
    np.testing.assert_allclose(before[0], after[0], atol=1e-6)
    x[9:] += 100
    changed, _ = family(x, y)
    np.testing.assert_array_equal(after[:9], changed[:9])
    with pytest.raises(ValueError):
        scores(np.zeros((2, 3)), np.ones((2, 3)))


def test_small_projection_to_tune(tmp_path):
    rng = np.random.default_rng(13)
    with (
        h5py.File(tmp_path / "cells.h5", "w") as cells,
        h5py.File(tmp_path / "checked.h5", "w") as checked,
        h5py.File(tmp_path / "out.h5", "w") as out,
        h5py.File(tmp_path / "repeat.h5", "w") as repeat,
    ):
        cells.attrs.update(fit=4, first_pass=16)
        cells["population"] = np.repeat(np.arange(6), 3)
        cells["barcode"] = np.arange(18).astype("S")
        cells["genes"] = np.arange(5).astype("S")
        cells["response_genes"] = np.arange(9).astype("S")
        cells["counts"] = rng.integers(0, 5, size=(18, 3)).astype("f4")
        cells["library"] = np.ones(18) * 100
        cells["response"] = rng.normal(size=(18, 9)).astype("f4")
        config = Arm(name="poisson_clip", device="cpu", workers=2)
        project_rows(
            cells,
            checked,
            config,
            np.eye(3, dtype="f4"),
            np.arange(3),
            {"poisson_rates": np.full(3, 0.01)},
        )
        dictionary(cells, checked, out, "cpu", rank=3)
        assert len(out["fit_cell_ids"]) == 12
        cells["response"][15:] = 999
        dictionary(cells, checked, repeat, "cpu", rank=3)
        for key in ("center", "decoder", "whitening_factor", "singular_values"):
            np.testing.assert_array_equal(out[key][:], repeat[key][:])
        _, _, pred, _, loss = optimize(
            rng.normal(size=(5, 9)), out["codes"][:4], 4, "cpu", epochs=2, width=2
        )
        result = scores(
            pred @ out["decoder"][:].T + out["center"][:], out["matched"][4:]
        )
        assert np.isfinite(loss).all() and np.isfinite(result["pearson"]).all()

    assert check(tmp_path / "checked.h5") == 18
    with h5py.File(tmp_path / "checked.h5", "r+") as saved:
        saved["h"][0, 0] = np.nextafter(saved["h"][0, 0], np.inf)
    with pytest.raises(ValueError, match="Lean rejected"):
        check(tmp_path / "checked.h5")


def test_replay_pins_original_atlas():
    """Changing the download source or either identity check requires review."""
    request = pipeline.K562_DOWNLOAD.spec.inputs["atlas"]
    assert str(request.url) == "https://ndownloader.figshare.com/files/35773219"
    assert request.expected_body_bytes == 10_661_879_995
    assert request.expected_body_sha256 == (
        "3e5a63a9e892b21029bb55fca4e12517a49aad7af6c14133ca63d12cf68c6cee"
    )


def test_offline_graph():
    graph = study("cpu", 2, resolve=False)
    stages = graph.variants["paired"].stages
    inputs = stages["prepare_cohort"].spec.inputs
    assert set(inputs) == set(SOURCES) | {"atlas", "candidates"}
    assert "atlas" not in SOURCES
    assert list(stages)[:2] == ["download_k562", "prepare_cohort"]
    assert inputs["atlas"].producer == stages["download_k562"]
    assert inputs["atlas"] == pipeline.qc.spec.inputs["atlas"] == pipeline.atlas
    assert sum(s.spec.kind == "download" for s in stages.values()) == 1
    run_id, producer = SOURCES["gene_partitions"]
    assert producer == "build_gene_partitions"
    assert pinned_run(run_id).endswith(f"/{run_id}/resolved.yaml")
    assert len(stages) == 12
    assert sum(s.spec.kind == "train" for s in stages.values()) == 3
    assert stages["compare_tune"].spec.kind == "diagnostic"
