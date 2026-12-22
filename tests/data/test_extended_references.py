"""Validate the pinned external-reference inventories and generated stages."""

import json

import pytest

from bami.data.extended_references import (
    ENCODE_ECLIP_PEAK_COUNT,
    GOCAM_HUMAN_MODEL_COUNT,
    human_gocam_download,
    human_gocam_ids,
    k562_eclip_download,
)


def _gocam_manifest(count: int = GOCAM_HUMAN_MODEL_COUNT) -> bytes:
    entries = [
        {"gocam": f"http://model.geneontology.org/{index:016x}"}
        for index in range(count)
    ]
    if entries:
        entries[-1] = {"gocam": "http://model.geneontology.org/R-HSA-1237112"}
    return json.dumps(entries).encode()


def _encode_accession(index: int) -> str:
    return f"ENCFFA{chr(65 + index // 26)}{chr(65 + index % 26)}"


def _eclip_manifest(count: int = ENCODE_ECLIP_PEAK_COUNT) -> bytes:
    graph = []
    for index in range(count):
        accession = _encode_accession(index)
        graph.append(
            {
                "accession": accession,
                "biological_replicates": [1, 2],
                "dataset": f"/experiments/ENCSR{index:03d}/",
                "file_size": index + 1,
                "href": f"/files/{accession}/@@download/{accession}.bed.gz",
                "md5sum": f"{index:032x}",
            }
        )
    return json.dumps({"@graph": graph}).encode()


def test_human_gocam_download_preserves_full_inventory() -> None:
    manifest = _gocam_manifest()
    ids = human_gocam_ids(manifest)
    batch = human_gocam_download(manifest)

    assert len(ids) == GOCAM_HUMAN_MODEL_COUNT
    assert ids[0] == "0000000000000000"
    assert ids[-1] == "R-HSA-1237112"
    assert batch.item_count == GOCAM_HUMAN_MODEL_COUNT
    assert batch.primary_output == "gocam_0000000000000000"


def test_human_gocam_download_rejects_inventory_drift() -> None:
    with pytest.raises(ValueError, match="inventory differs"):
        human_gocam_download(_gocam_manifest(GOCAM_HUMAN_MODEL_COUNT - 1))


def test_k562_eclip_download_selects_merged_replicates() -> None:
    payload = json.loads(_eclip_manifest())
    payload["@graph"].append(
        {
            "accession": "ENCFFZZZ",
            "biological_replicates": [1],
            "dataset": "/experiments/ENCSRZZZ/",
            "file_size": 100,
            "href": "/files/ENCFFZZZ/@@download/ENCFFZZZ.bed.gz",
            "md5sum": "f" * 32,
        }
    )

    batch = k562_eclip_download(json.dumps(payload).encode())

    assert batch.item_count == ENCODE_ECLIP_PEAK_COUNT
    assert batch.primary_output == "eclip_encffaaa"


def test_k562_eclip_download_rejects_duplicate_assays() -> None:
    payload = json.loads(_eclip_manifest())
    payload["@graph"][1]["dataset"] = payload["@graph"][0]["dataset"]

    with pytest.raises(ValueError, match="inventory differs"):
        k562_eclip_download(json.dumps(payload).encode())

