"""Verify the TxPert boundary, catalog alignment and uint8 interpretation."""

import json
import pickle
import zlib
from hashlib import sha256
from types import SimpleNamespace

import pytest

from bami.data import gene_partitions as gp
from bami.data.gene_partitions import Split
from scripts.data.build_gene_partitions import txpert_download


def test_catalog_order_and_expansion():
    # Deliberately reverse source order and leave C out of the benchmark.
    catalog = [
        {"perturbation_symbol": g, "hgnc_id": f"HGNC:{i}"}
        for i, g in enumerate("ABCDE", start=1)
    ]
    assigned = {"E": Split.FIT, "D": Split.TUNE, "B": Split.HOLD, "A": Split.TUNE}
    assert gp.partition_bytes(catalog, assigned) == bytes([1, 2, 0, 1, 0])
    with pytest.raises(ValueError, match="absent"):
        gp.partition_bytes(catalog, {**assigned, "Z": Split.HOLD})


def test_source_range():
    source = txpert_download().spec
    request = source.inputs["txpert_deflate"]
    assert request.headers["range"] == "bytes=678051214-678055770"
    assert request.expected_body_bytes == 4557
    assert source.policy.accepted_statuses == {206}
    assert set(source.outputs) == {"txpert_deflate"}


def test_pins_reject_replacements():
    with pytest.raises(ValueError, match="gene catalog"):
        gp.partition_catalog(b"[]")
    with pytest.raises(ValueError, match="TxPert"):
        gp.txpert_assignments(b"untrusted")


def test_parse_released_layout(monkeypatch):
    def read(source):
        payload = pickle.dumps(source, protocol=4)
        monkeypatch.setattr(gp, "TXPERT_SHA256", sha256(payload).hexdigest())
        return gp.txpert_assignments(payload)

    source = {
        "test": [f"H{i}+ctrl" for i in range(272)],
        "train": ["ctrl", *(f"F{i}+ctrl" for i in range(733))],
        "val": [f"T{i}+ctrl" for i in range(82)],
    }
    result = read(source)
    assert len(result) == 1087 and "ctrl" not in result
    assert (result["F0"], result["T0"], result["H0"]) == (0, 1, 2)
    with pytest.raises(ValueError, match="counts"):
        read({**source, "val": []})
    with pytest.raises(ValueError, match="Repeated"):
        read({**source, "val": ["H0+ctrl"]})
    with pytest.raises(ValueError, match="intervention"):
        read({**source, "val": ["A+B"]})


def test_count_preserving_substitution(monkeypatch):
    original = bytes(1703) + bytes([1]) * 82 + bytes([2]) * 272
    monkeypatch.setattr(gp, "PARTITION_SHA256", sha256(original).hexdigest())
    gp.check_partition(original)
    with pytest.raises(ValueError, match="assignments"):
        gp.check_partition(original[::-1])
    for corrupt in (original[:-1], original + b"\0", b"\3" + original[1:]):
        with pytest.raises(ValueError, match="length"):
            gp.check_partition(corrupt)


def test_producer_writes_raw_bytes_in_catalog_order(tmp_path, monkeypatch):
    """A nonalphabetic release plus new genes still yields one byte per catalog row."""
    rows = [
        {"perturbation_symbol": f"G{i:04d}", "hgnc_id": f"HGNC:{2057 - i}"}
        for i in range(2057)
    ]
    catalog = json.dumps(rows).encode()
    # Create an independent test oracle with interleaved validation and test rows.
    expected = bytearray(2057)
    expected[0:164:2] = bytes([1]) * 82
    expected[1:545:2] = bytes([2]) * 272
    labels = {k: [] for k in range(3)}
    for row, code in zip(rows, expected, strict=True):
        labels[code].append(row["perturbation_symbol"] + "+ctrl")
    raw = pickle.dumps(
        {
            "test": labels[2][::-1],
            "train": ["ctrl", *labels[0][-733:]],
            "val": labels[1][::-1],
        },
        protocol=4,
    )
    monkeypatch.setattr(gp, "CATALOG_SHA256", sha256(catalog).hexdigest())
    monkeypatch.setattr(gp, "TXPERT_SHA256", sha256(raw).hexdigest())
    monkeypatch.setattr(gp, "PARTITION_SHA256", sha256(expected).hexdigest())
    (tmp_path / "gene_catalog").write_bytes(catalog)
    (tmp_path / "txpert_deflate").write_bytes(zlib.compress(raw, wbits=-15))
    outputs = {k: tmp_path / k for k in ("txpert_split", "gene_partitions")}
    gp.build_gene_partitions(
        SimpleNamespace(input_file=tmp_path.joinpath, outputs=outputs)
    )
    assert outputs["txpert_split"].read_bytes() == raw
    assert outputs["gene_partitions"].read_bytes() == expected
    with pytest.raises(ValueError, match="gene catalog"):
        gp.partition_catalog(json.dumps(rows[::-1]).encode())


@pytest.mark.parametrize("field", ["perturbation_symbol", "hgnc_id"])
def test_catalog_must_be_one_to_one(monkeypatch, field):
    rows = [
        {"perturbation_symbol": "A", "hgnc_id": "HGNC:1"},
        {"perturbation_symbol": "B", "hgnc_id": "HGNC:2"},
    ]
    rows[1][field] = rows[0][field]
    raw = json.dumps(rows).encode()
    monkeypatch.setattr(gp, "CATALOG_SHA256", sha256(raw).hexdigest())
    with pytest.raises(ValueError, match="Duplicate"):
        gp.partition_catalog(raw)
