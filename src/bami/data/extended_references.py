"""Declare VIPER downloads for four external biological reference sources."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from viper.authoring import StageDraft, download
from viper.http import HttpRequestSpec, HttpRetrievalPolicy
from viper.outputs import output
from viper.roles import DataRole

HEADERS = {"user-agent": "BAMI/0.1 (research reference download; HTTPX)"}

GOCAM_HUMAN_MANIFEST_URL = (
    "https://api.geneontology.org/api/taxon/NCBITaxon:9606/models"
)
GOCAM_HUMAN_MANIFEST_BYTES = 89_196
GOCAM_HUMAN_MANIFEST_SHA256 = (
    "941b944d18a9e47b724fdd10691309b3963d0697d5c10066ccc7c9dcc46c9abc"
)
GOCAM_HUMAN_MODEL_COUNT = 1_520

ENCODE_ECLIP_MANIFEST_URL = (
    "https://www.encodeproject.org/search/"
    "?type=File&assay_title=eCLIP&biosample_ontology.term_name=K562"
    "&status=released&file_format=bed&assembly=GRCh38"
    "&format=json&frame=object&limit=all"
)
ENCODE_ECLIP_MANIFEST_BYTES = 1_276_893
ENCODE_ECLIP_MANIFEST_SHA256 = (
    "4fc8beb6efb7ca081e6bcc9bbf9aafed3e7b3365fd9ccd36f1602fce67842818"
)
ENCODE_ECLIP_PEAK_COUNT = 145

GOCAM_HUMAN_MANIFEST_DOWNLOAD = download(
    stage_id="download_human_gocam_manifest",
    inputs={
        "gocam_human_manifest": HttpRequestSpec(
            url=GOCAM_HUMAN_MANIFEST_URL,
            version="gene-ontology:human-gocam-manifest:2026-12-22",
            headers=HEADERS,
            expected_body_bytes=GOCAM_HUMAN_MANIFEST_BYTES,
            expected_body_sha256=GOCAM_HUMAN_MANIFEST_SHA256,
        )
    },
    outputs={
        "gocam_human_manifest": output(
            relative_path="go-cam/human-models.json",
            data_role=DataRole.BENCHMARK,
        )
    },
    http="httpx",
)

ENCODE_ECLIP_MANIFEST_DOWNLOAD = download(
    stage_id="download_k562_eclip_manifest",
    inputs={
        "encode_eclip_manifest": HttpRequestSpec(
            url=ENCODE_ECLIP_MANIFEST_URL,
            version="encode:k562:eclip:grch38:released:2026-12-22",
            headers=HEADERS,
            expected_body_bytes=ENCODE_ECLIP_MANIFEST_BYTES,
            expected_body_sha256=ENCODE_ECLIP_MANIFEST_SHA256,
        )
    },
    outputs={
        "encode_eclip_manifest": output(
            relative_path="encode/k562-eclip-grch38.json",
            data_role=DataRole.BENCHMARK,
        )
    },
    http="httpx",
)

EPIFACTORS_21_FILES = {
    "epifactors_proteins": (
        "EpiGenes_main.csv",
        378_810,
        "4997647dccc97e067ff1a59408f7b3482746a1bdc00b7c37a32627899d2cbd63",
    ),
    "epifactors_complexes": (
        "EpiGenes_complexes.csv",
        40_312,
        "d5c4d6fcfa018517a89c5cd96a70f4afe5e0d5dc74e0558f0d6f5eb397e6abb4",
    ),
    "epifactors_histones": (
        "EpiGenes_histones.csv",
        24_323,
        "5d31782c36812a5fc68aa8ed453bf8e7d4d4c71d81e14d1ce2a1ad4ec6fc17b0",
    ),
    "epifactors_lncrnas": (
        "EpiGenes_lncrnas.csv",
        38_929,
        "e36df63ba2f5ec08d48d002694545f954645f0e341de7c011fa286d8bcbcb5e1",
    ),
}

EPIFACTORS_21_DOWNLOAD = download(
    stage_id="download_epifactors_21",
    inputs={
        name: HttpRequestSpec(
            url=f"https://epifactors.autosome.org/public_data/v2.1/{filename}",
            version=f"epifactors:2.1:{filename}",
            headers=HEADERS,
            expected_body_bytes=size,
            expected_body_sha256=sha256,
        )
        for name, (filename, size, sha256) in EPIFACTORS_21_FILES.items()
    },
    outputs={
        name: output(
            relative_path=f"epifactors/2.1/{filename}",
            data_role=DataRole.BENCHMARK,
        )
        for name, (filename, _, _) in EPIFACTORS_21_FILES.items()
    },
    http="httpx",
)

DEPMAP_24Q4_FILES = {
    "depmap_gene_effect": (
        "CRISPRGeneEffect.csv",
        51064667,
        428_678_699,
        "6edf7ade09b9b34199210b559d4745d3",
    ),
    "depmap_models": (
        "Model.csv",
        51065297,
        645_696,
        "675210d17675f3517b0ce39a3c274f16",
    ),
}

DEPMAP_24Q4_DOWNLOAD = download(
    stage_id="download_depmap_24q4",
    inputs={
        name: HttpRequestSpec(
            url=f"https://ndownloader.figshare.com/files/{file_id}",
            version=f"depmap:24Q4:figshare:27993248:{file_id}:md5:{md5}",
            headers=HEADERS,
            expected_body_bytes=size,
        )
        for name, (_, file_id, size, md5) in DEPMAP_24Q4_FILES.items()
    },
    outputs={
        name: output(
            relative_path=f"depmap/24Q4/{filename}",
            data_role=DataRole.BENCHMARK,
        )
        for name, (filename, _, _, _) in DEPMAP_24Q4_FILES.items()
    },
    http="httpx",
)


@dataclass(frozen=True)
class ReferenceDownloadBatch:
    """Return one generated download stage and its deterministic primary output."""

    stage: StageDraft
    primary_output: str
    item_count: int


def _decode_json(raw: bytes, label: str) -> Any:
    try:
        return json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{label} is invalid JSON") from exc


def human_gocam_ids(manifest: bytes) -> tuple[str, ...]:
    """Validate the pinned human manifest and return canonical GO-CAM IDs."""
    payload = _decode_json(manifest, "GO-CAM manifest")
    if not isinstance(payload, list):
        raise TypeError("GO-CAM manifest requires a list")
    ids: list[str] = []
    for item in payload:
        if not isinstance(item, dict) or set(item) != {"gocam"}:
            raise ValueError("GO-CAM manifest entry has an unexpected shape")
        uri = item["gocam"]
        if not isinstance(uri, str):
            raise TypeError("GO-CAM manifest URI requires text")
        model_id = uri.removeprefix("http://model.geneontology.org/")
        if not re.fullmatch(r"(?:[0-9a-f]{16}|R-HSA-[0-9]+)", model_id):
            raise ValueError("GO-CAM manifest contains an unexpected model ID")
        ids.append(model_id)
    selected = tuple(sorted(ids))
    if len(selected) != GOCAM_HUMAN_MODEL_COUNT or len(set(selected)) != len(selected):
        raise ValueError("GO-CAM human model inventory differs from the pinned release")
    return selected


def human_gocam_download(manifest: bytes) -> ReferenceDownloadBatch:
    """Build a bounded VIPER stage for every human GO-CAM JSON model."""
    ids = human_gocam_ids(manifest)
    inputs = {
        f"gocam_{model_id.lower().replace('-', '_')}": HttpRequestSpec(
            url=f"https://current.geneontology.org/go-cams/json/{model_id}.json",
            version=(
                "gene-ontology:gocam-json:human:"
                f"{GOCAM_HUMAN_MANIFEST_SHA256}:{model_id}"
            ),
            headers=HEADERS,
        )
        for model_id in ids
    }
    outputs = {
        f"gocam_{model_id.lower().replace('-', '_')}": output(
            relative_path=f"go-cam/human/{model_id}.json",
            data_role=DataRole.BENCHMARK,
        )
        for model_id in ids
    }
    stage = download(
        stage_id="download_human_gocam_models",
        inputs=inputs,
        outputs=outputs,
        http="httpx",
        policy=HttpRetrievalPolicy(
            allowed_schemes=frozenset({"https"}),
            allowed_hosts=frozenset({"current.geneontology.org"}),
            allowed_ports=frozenset({443}),
            max_redirects=3,
            max_body_bytes=64 * 1024**2,
            timeout_seconds=600,
            inactivity_timeout_seconds=300,
        ),
    )
    return ReferenceDownloadBatch(
        stage=stage,
        primary_output=f"gocam_{ids[0].lower().replace('-', '_')}",
        item_count=len(ids),
    )


def _eclip_peak_records(manifest: bytes) -> tuple[dict[str, Any], ...]:
    payload = _decode_json(manifest, "ENCODE eCLIP manifest")
    if not isinstance(payload, dict) or not isinstance(payload.get("@graph"), list):
        raise TypeError("ENCODE eCLIP manifest requires an @graph list")
    selected: list[dict[str, Any]] = []
    for raw in payload["@graph"]:
        if not isinstance(raw, dict):
            raise TypeError("ENCODE eCLIP file entry requires an object")
        if raw.get("biological_replicates") != [1, 2]:
            continue
        accession = raw.get("accession")
        href = raw.get("href")
        size = raw.get("file_size")
        md5 = raw.get("md5sum")
        if not isinstance(accession, str) or not re.fullmatch(
            r"ENCFF[A-Z0-9]{6}", accession
        ):
            raise ValueError("ENCODE eCLIP entry has an unexpected accession")
        if not isinstance(href, str) or not href.startswith(f"/files/{accession}/"):
            raise ValueError("ENCODE eCLIP entry has an unexpected download path")
        if not isinstance(size, int) or size <= 0:
            raise ValueError("ENCODE eCLIP entry has an unexpected file size")
        if not isinstance(md5, str) or not re.fullmatch(r"[0-9a-f]{32}", md5):
            raise ValueError("ENCODE eCLIP entry has an unexpected MD5")
        selected.append(raw)
    selected.sort(key=lambda item: item["accession"])
    accessions = tuple(item["accession"] for item in selected)
    datasets = tuple(item.get("dataset") for item in selected)
    if (
        len(selected) != ENCODE_ECLIP_PEAK_COUNT
        or len(set(accessions)) != len(selected)
        or len(set(datasets)) != len(selected)
    ):
        raise ValueError("ENCODE merged-peak inventory differs from the pinned manifest")
    return tuple(selected)


def k562_eclip_download(manifest: bytes) -> ReferenceDownloadBatch:
    """Build a VIPER stage for one merged GRCh38 peak file per eCLIP assay."""
    records = _eclip_peak_records(manifest)
    inputs = {
        f"eclip_{record['accession'].lower()}": HttpRequestSpec(
            url=f"https://www.encodeproject.org{record['href']}",
            version=(
                "encode:k562:eclip:grch38:merged:"
                f"{record['accession']}:md5:{record['md5sum']}"
            ),
            headers=HEADERS,
            expected_body_bytes=record["file_size"],
        )
        for record in records
    }
    outputs = {
        f"eclip_{record['accession'].lower()}": output(
            relative_path=f"encode/k562-eclip/{record['accession']}.bed.gz",
            data_role=DataRole.BENCHMARK,
        )
        for record in records
    }
    first = records[0]["accession"].lower()
    return ReferenceDownloadBatch(
        stage=download(
            stage_id="download_k562_eclip_merged_peaks",
            inputs=inputs,
            outputs=outputs,
            http="httpx",
            policy=HttpRetrievalPolicy(
                allowed_schemes=frozenset({"https"}),
                allowed_hosts=frozenset({"www.encodeproject.org"}),
                allowed_ports=frozenset({443}),
                max_redirects=5,
                max_body_bytes=max(record["file_size"] for record in records),
                timeout_seconds=1_800,
                inactivity_timeout_seconds=300,
                allow_https_cross_origin_redirects=True,
            ),
        ),
        primary_output=f"eclip_{first}",
        item_count=len(records),
    )


__all__ = [
    "DEPMAP_24Q4_DOWNLOAD",
    "ENCODE_ECLIP_MANIFEST_DOWNLOAD",
    "EPIFACTORS_21_DOWNLOAD",
    "GOCAM_HUMAN_MANIFEST_DOWNLOAD",
    "ReferenceDownloadBatch",
    "human_gocam_download",
    "human_gocam_ids",
    "k562_eclip_download",
]

