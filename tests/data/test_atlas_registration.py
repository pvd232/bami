"""A manifest upgrade must preserve both the identity chain and raw bytes."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path

import pytest

from bami.data.atlas_registration import LEGACY_PATH, copy_checked, download_identity


@pytest.mark.parametrize("index", [0, 1, 2])
def test_corrupt_manifest(index):
    base = Path(__file__).resolve().parents[2] / LEGACY_PATH
    docs = [
        (base / "resolved.yaml").read_bytes(),
        (base / "attempts/1/resolved.yaml").read_bytes(),
        b"",
    ]
    docs[index] += b"x"
    with pytest.raises(
        ValueError, match="digest differs" if index == 0 else "member differs"
    ):
        download_identity(*docs)


def test_copy_checked_requires_content_and_length(tmp_path):
    data = b"frozen source"
    expected = {"sha256": sha256(data).hexdigest(), "bytes": len(data)}
    path = tmp_path / "atlas"
    copy_checked(BytesIO(data), path, expected)
    assert path.read_bytes() == data
    for changed in (data[:-1], data + b"\0", data[::-1]):
        with pytest.raises(ValueError, match="atlas bytes differ"):
            copy_checked(BytesIO(changed), path, expected)
