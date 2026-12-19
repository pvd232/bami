"""Check the annotation source inventory and exact-response integrity checks."""

import hashlib
from pathlib import Path

import pytest

from bami.data.annotation_sources import (
    read_annotation_sources,
    verify_annotation_source,
)


def test_pinned_source_inventory() -> None:
    sources = read_annotation_sources(Path("config/annotation_sources.json"))
    assert len(sources) == 34
    assert sum(source["bytes"] for source in sources) == 35_066_417


def test_source_integrity(tmp_path: Path) -> None:
    source = read_annotation_sources(Path("config/annotation_sources.json"))[0].copy()
    path = tmp_path / source["filename"]
    original = b"example"
    source["bytes"] = len(original)
    source["sha256"] = hashlib.sha256(original).hexdigest()
    path.write_bytes(original)
    verify_annotation_source(path.read_bytes(), source)
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest"):
        verify_annotation_source(path.read_bytes(), source)
    path.write_bytes(b"short")
    with pytest.raises(ValueError, match="size"):
        verify_annotation_source(path.read_bytes(), source)
