"""Pinned external GO sources for the Dixit comparison."""

from hashlib import sha256
from io import BytesIO
from json import loads
from pathlib import Path
from urllib.parse import urlencode

import numpy as np
from viper.authoring import StageDraft, download
from viper.http import HttpRequestSpec, HttpRetrievalPolicy
from viper.outputs import output
from viper.roles import DataRole

HEADERS = {"user-agent": "BAMI/0.1 (research reference download; HTTPX)"}
BATCH_SIZE = 75
GO_RELEASE = "2025-02-06"
MART = "https://may2025.archive.ensembl.org/biomart/martservice"
FIT_RUN = "01MA6FWJRNNB73PBVV64BGYM6B"
FIT_SHA = "ad810a0fc4ecdd2e1d8ce8efa1d4bf708662fb2b18bcd9b2714b56f15e6d9ef0"


def go_batch_url(genes: list[str]) -> str:
    """Preserve the precise XML request used during source validation."""
    query = (
        '<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE Query>'
        '<Query virtualSchemaName="default" formatter="TSV" header="1" '
        'uniqueRows="1" count="" datasetConfigVersion="0.6">'
        '<Dataset name="hsapiens_gene_ensembl" interface="default">'
        '<Filter name="ensembl_gene_id" value="' + ",".join(genes) + '"/>'
        '<Attribute name="ensembl_gene_id"/><Attribute name="go_id"/>'
        '<Attribute name="name_1006"/><Attribute name="go_linkage_type"/>'
        "</Dataset></Query>"
    )
    return MART + "?" + urlencode({"query": query})


def dixit_go_download(candidate_path: Path, pin_path: Path) -> StageDraft:
    """Download the versioned ontology and annotations for the exact panel."""
    raw = candidate_path.read_bytes()
    if sha256(raw).hexdigest() != FIT_SHA:
        raise ValueError("Unexpected candidate source")
    with np.load(BytesIO(raw), allow_pickle=False) as fit:
        genes = fit["gene_ids"].tolist()
    if len(genes) != 2000 or len(set(genes)) != 2000:
        raise ValueError("Unexpected gene panel")
    pins = loads(pin_path.read_text())
    if [p["batch"] for p in pins] != list(range(27)):
        raise ValueError("Unexpected request inventory")

    inputs = {
        "go_ontology": HttpRequestSpec(
            url=f"https://release.geneontology.org/{GO_RELEASE}/ontology/go-basic.obo",
            version=f"gene-ontology:{GO_RELEASE}:go-basic",
            headers=HEADERS,
            expected_body_bytes=31_280_392,
            expected_body_sha256="36e1bfab44384d0d371857c24efa068335a6febeafc26b383790fe3c83d55cfb",
        ),
    }
    outputs = {
        "go_ontology": output(
            relative_path="go-basic.obo", data_role=DataRole.BENCHMARK
        ),
    }
    for pin in pins:
        i = pin["batch"]
        name = f"go_annotations_{i:02d}"
        inputs[name] = HttpRequestSpec(
            url=go_batch_url(genes[i * BATCH_SIZE : (i + 1) * BATCH_SIZE]),
            headers=HEADERS,
            version=f"ensembl:114:panel:{FIT_RUN}:batch:{i}",
            expected_body_bytes=pin["bytes"],
            expected_body_sha256=pin["sha256"],
        )
        outputs[name] = output(
            relative_path=f"{name}.tsv", data_role=DataRole.BENCHMARK
        )
    return download(
        stage_id="download_dixit_go_reference",
        inputs=inputs,
        outputs=outputs,
        http="httpx",
        policy=HttpRetrievalPolicy(
            allowed_schemes=frozenset({"https"}),
            allowed_hosts=frozenset(
                {"release.geneontology.org", "may2025.archive.ensembl.org"}
            ),
            allowed_ports=frozenset({443}),
            max_redirects=5,
            max_body_bytes=31_280_392,
            timeout_seconds=600,
            inactivity_timeout_seconds=120,
            allow_https_cross_origin_redirects=True,
        ),
    )
