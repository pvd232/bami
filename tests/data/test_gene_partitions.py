"""Verify the TxPert boundary, catalog alignment and uint8 interpretation."""

import pickle
from hashlib import sha256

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
