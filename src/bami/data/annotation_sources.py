"""Register the original database files used to construct the Hopfield prior.

The HGNC JSON contains human gene records, including approved symbols,
gene groups, and links to UniProt accessions. The 33 UniProt TSV files
contain protein-associated GO terms and keywords (plus unused domain IDs).

Import preserves the downloaded bytes and checks their SHA-256 digests.
Parsing and gene-to-annotation joins belong to downstream stages.
"""

import hashlib
from pathlib import Path
from typing import NotRequired, TypedDict

from pydantic import TypeAdapter
from viper.artifact_values import Readable
from viper.config import BuildConfig
from viper.stages import StageContext, build


class AnnotationSource(TypedDict):
    """Metadata for one downloaded HGNC JSON or UniProt TSV file.

    The manifest identifies which files produced the annotation matrix.
    SHA-256 identifies their contents independently of where they are stored.
    """

    # Logical name under which VIPER stores the file.
    name: str
    # Original filename of the database download.
    filename: str
    # Exact file size in bytes, checked before publication.
    bytes: int
    # Hexadecimal SHA-256 digest of the complete downloaded file.
    sha256: str
    # Original database request URL, including any query parameters.
    source_url: str
    # Archived copy of the original file, when available.
    archive_url: NotRequired[str]
    # Recorded retrieval date or pinned response digest.
    version: str
    # Path of the corresponding raw file in the RICO reference project.
    reference_path: str


class AnnotationManifest(TypedDict):
    """Inventory of the 34 raw files recovered from the RICO reference."""

    # Repository that recorded the original downloads.
    reference_repository: str
    # Git revision anchoring that inventory.
    reference_commit: str
    # HGNC JSON followed by the 33 consecutively numbered UniProt TSV files.
    sources: list[AnnotationSource]


def read_annotation_sources(path: Path | Readable) -> list[AnnotationSource]:
    """Load the manifest and check its inventory against the pinned file names.

    Args:
        path: JSON manifest, supplied as a local file or VIPER input.

    Returns:
        One HGNC file record followed by all 33 UniProt chunk records.

    Raises:
        ValueError: The manifest names or ordering differ from the expected
            inventory, or its JSON fields fail schema validation.
    """
    sources = TypeAdapter(AnnotationManifest).validate_json(path.read_bytes())[
        "sources"
    ]
    expected = [("hgnc_complete_set", "hgnc_complete_set.json")] + [
        (f"uniprot_chunk_{i:03d}", f"chunk_{i:03d}.tsv") for i in range(33)
    ]
    if [(source["name"], source["filename"]) for source in sources] != expected:
        raise ValueError("Annotation manifest differs from the pinned source inventory")
    return sources


def verify_annotation_source(contents: bytes, source: AnnotationSource) -> None:
    """Check that a downloaded file matches its manifest entry byte-for-byte.

    Args:
        contents: Complete raw file contents, before decoding or parsing.
        source: Recorded file size and SHA-256 digest.

    Raises:
        ValueError: The size or digest differs from the manifest.
    """
    if len(contents) != source["bytes"]:
        raise ValueError(f"Annotation source size differs: {source['name']}")
    digest = hashlib.sha256(contents).hexdigest()
    if digest != source["sha256"]:
        raise ValueError(f"Annotation source digest differs: {source['name']}")


@build(config=BuildConfig)
def import_annotation_sources(context: StageContext[BuildConfig]) -> None:
    """Register the verified HGNC JSON, UniProt TSVs, and source manifest.

    VIPER inputs:
        source_manifest: JSON inventory with expected file identities.
        hgnc_complete_set and uniprot_chunk_000 through uniprot_chunk_032:
            Raw database downloads.

    VIPER outputs:
        source_manifest and one artifact per raw file, preserving exact bytes.

    A size or SHA-256 mismatch aborts the import.
    """
    manifest = context.input_file("source_manifest")
    sources = read_annotation_sources(manifest)

    # Validate each original response before publishing the exact bytes.
    for source in sources:
        contents = context.input_file(source["name"]).read_bytes()
        verify_annotation_source(contents, source)
        context.outputs[source["name"]].write_bytes(contents)

    # Publish the source identities alongside the raw responses.
    context.outputs["source_manifest"].write_bytes(manifest.read_bytes())
