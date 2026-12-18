"""Check the inputs and exact result of the retention metric in cell selection."""

import json
from fractions import Fraction
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch

import h5py
import numpy as np
import pytest
from viper import _metric_records, ontology
from viper.stages import StageContext

from bami.data.fast_h5ad import FastH5ADLoader
from bami.data.qc import CellQcConfig, _bind_retention, qc, select_cells
from bami.diagnostics.cell_retention import cell_retention


@pytest.fixture(autouse=True)
def registry(tmp_path: Path):
    with _metric_records.stage_results(tmp_path):
        yield


@pytest.fixture
def context(tmp_path: Path) -> Mock:
    stream = BytesIO()
    with h5py.File(stream, "w") as atlas:
        # The two high-count cells fail the same control-derived QC bounds.
        atlas["X"] = [[10], [10], [500], [500]]
        atlas["obs/_index"] = [b"a", b"b", b"c", b"d"]
        atlas["obs/gene"] = [b"non-targeting"] * 3 + [b"perturbed"]
        atlas["var/_index"] = [b"gene"]
    stream.seek(0)
    stage = Mock(spec=StageContext)
    stage.config = CellQcConfig(chunk_size=2)
    stage.input_file.return_value.open.return_value = stream
    stage.metrics = {cell_retention: Mock()}
    stage.outputs = {"cell_qc": tmp_path / "cell_qc.json"}
    return stage


def test_retains_perturbed_cell_without_masking_qc_failure(context: Mock) -> None:
    evaluate = context.metrics[cell_retention].evaluate
    evaluate.return_value.exact.return_value = Fraction(3, 4)

    with patch("bami.data.qc._bind_retention") as bind:
        select_cells(context)
        bind.assert_called_once()

    evaluate.assert_called_once()
    controls, passes_qc = evaluate.call_args.args
    np.testing.assert_array_equal(controls, [True, True, True, False], strict=True)
    np.testing.assert_array_equal(passes_qc, [True, True, False, False], strict=True)
    assert evaluate.call_args.kwargs == {"require_certified": True}
    evaluate.return_value.exact.assert_called_once_with("retention")
    record = json.loads(context.outputs["cell_qc"].read_text())
    assert record["qc_cell_indices"] == [0, 1, 3]
    assert record["qc_cell_ids"] == ["a", "b", "d"]
    assert record["qc_cell_count"] == 3


def test_rejects_inconsistent_rate_before_writing_selection(context: Mock) -> None:
    # A comparison using rounded binary64 values would miss this discrepancy.
    wrong = Fraction(3, 4) + Fraction(1, 2**60)
    assert float(wrong) == 0.75
    context.metrics[cell_retention].evaluate.return_value.exact.return_value = wrong

    with pytest.raises(ValueError, match="certified retention differs"):
        select_cells(context)

    assert not context.outputs["cell_qc"].exists()


def test_qc_repeated_across_chunk_sizes(context: Mock) -> None:
    with FastH5ADLoader(context.input_file("atlas").open()) as atlas:
        first = qc(atlas, CellQcConfig(chunk_size=1))
        second = qc(atlas, CellQcConfig(chunk_size=4))
    assert first.ref != second.ref
    assert first.selection == second.selection
    assert first.passes_qc.tolist() == [True, True, False, False]
    assert not first.passes_qc.flags.writeable
    assert not first.is_control.flags.writeable


def test_rejects_same_rate_for_different_cells(context: Mock) -> None:
    with FastH5ADLoader(context.input_file("atlas").open()) as atlas:
        result = qc(atlas, context.config)
    # Swap the decisions for two controls. Both selections still retain 3/4.
    with _metric_records._records(write=True) as store:
        swapped = store.publish(
            ontology.Data(format="viper/boolean-column/1", content=bytes([1, 0, 1, 0]))
        )
        control = store.resolve(result.ref.select("is_control"))
        producer = store.begin_call(
            "metric",
            "a" * 64,
            (("is_control", control), ("passes_qc", swapped)),
            ("retention", "exclusion"),
        )
    rate = Mock(producer=producer)
    with pytest.raises(ValueError, match="inputs differ"):
        _bind_retention(result, rate)
