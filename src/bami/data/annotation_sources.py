"""Preserve the original HGNC and UniProt responses for annotation construction."""

import hashlib
from pathlib import Path
from shutil import copyfile
from typing import TypedDict

from pydantic import TypeAdapter
from viper.config import BuildConfig
from viper.stages import StageContext, build


class AnnotationSource(TypedDict):
    """Identity of an original provider response."""

    name: str
    filename: str
    bytes: int
    sha256: str
    source_url: str
    version: str
    reference_path: str


class AnnotationManifest(TypedDict):
    reference_repository: str
    reference_commit: str
    sources: list[AnnotationSource]


def read_annotation_sources(path: Path) -> list[AnnotationSource]:
    """Read the ordered HGNC and UniProt response declarations."""
    sources = TypeAdapter(AnnotationManifest).validate_json(path.read_bytes())[
        "sources"
    ]
    expected = [("hgnc_complete_set", "hgnc_complete_set.json")] + [
        (f"uniprot_chunk_{i:03d}", f"chunk_{i:03d}.tsv") for i in range(33)
    ]
    if [(source["name"], source["filename"]) for source in sources] != expected:
        raise ValueError("Annotation manifest differs from the pinned source inventory")
    return sources


def verify_annotation_source(path: Path, source: AnnotationSource) -> None:
    """Require the exact original response bytes and SHA-256 digest."""
    if path.stat().st_size != source["bytes"]:
        raise ValueError(f"Annotation source size differs: {source['name']}")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != source["sha256"]:
        raise ValueError(f"Annotation source digest differs: {source['name']}")


@build(config=BuildConfig)
def import_annotation_sources(context: StageContext[BuildConfig]) -> None:
    """Publish verified provider responses without fitting or parsing their contents."""
    manifest = context.input_file("source_manifest")
    sources = read_annotation_sources(manifest)

    # Validate each original response before publishing the exact bytes.
    for source in sources:
        path = context.input_file(source["name"])
        verify_annotation_source(path, source)
        copyfile(path, context.outputs[source["name"]])

    # Publish the source identities alongside the raw responses.
    copyfile(manifest, context.outputs["source_manifest"])
