"""Carry the historical K562 download forward without changing its bytes.

The original run predates nested VIPER snapshot references. Preserve the
original terminal, attempt and download records as evidence. Only the new
registration receives a current run identity.
"""

import json
from hashlib import sha256
from pathlib import Path
from typing import BinaryIO

import yaml
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.atlas import K562_REQUEST

LEGACY_RUN = "01M9TJMCVBG8K0FAWF0AAE3MRC"
LEGACY_PATH = f"experiments/bami_preparation/runs/baseline/{LEGACY_RUN}"
TERMINAL_SHA256 = "651dfa890aebb54db124b676f597ea6e5a76cfb2c85b80bf329af283f35e5eca"


def download_identity(terminal: bytes, attempt: bytes, download: bytes) -> dict:
    """Follow the exact authenticated path from run to successful download."""
    if sha256(terminal).hexdigest() != TERMINAL_SHA256:
        raise ValueError("historical run digest differs")
    run = yaml.safe_load(terminal)
    if run["status"] != "succeeded" or run["successful_attempt_id"] != 1:
        raise ValueError("expected success on attempt 1")

    def verified(data, ref):
        if len(data) != ref["bytes"] or sha256(data).hexdigest() != ref["sha256"]:
            raise ValueError("historical manifest member differs")
        return yaml.safe_load(data)

    record = verified(attempt, run["attempts"][0])
    if record["status"] != "succeeded" or record["attempt_id"] != 1:
        raise ValueError("historical attempt differs")
    [stage] = [s for s in record["resolved_stages"] if s["stage_id"] == "download_k562"]
    resolved = verified(download, stage["resolved_spec"])
    atlas = resolved["artifacts"]["atlas"]["file"]
    if (
        atlas["bytes"] != K562_REQUEST.expected_body_bytes
        or atlas["sha256"] != K562_REQUEST.expected_body_sha256
        or atlas["path"] != f"{LEGACY_PATH}/artifacts/download_k562/atlas/k562.h5ad"
    ):
        raise ValueError("legacy atlas differs from the K562 source pin")
    return atlas


def copy_checked(stream: BinaryIO, output: Path, identity: dict) -> None:
    """Hash bounded chunks as they are written and reject a partial payload."""
    digest = sha256()
    with output.open("wb") as dest:
        while chunk := stream.read(8 * 1024**2):
            digest.update(chunk)
            dest.write(chunk)
        if dest.tell() != identity["bytes"] or digest.hexdigest() != identity["sha256"]:
            raise ValueError("atlas bytes differ from the historical download")


@build(config=BuildConfig)
def register_k562_atlas(context: StageContext[BuildConfig]) -> None:
    """Issue a current VIPER reference to the verified legacy artifact."""
    docs = [
        context.input_file(k).read_bytes() for k in ("terminal", "attempt", "download")
    ]
    atlas = download_identity(*docs)
    with context.input_file("raw_atlas").open() as stream:
        copy_checked(stream, context.outputs["atlas"], atlas)
    receipt = {
        "source_run": LEGACY_RUN,
        "source_stage": "download_k562",
        "source_output": "atlas",
        "manifest_sha256": [sha256(doc).hexdigest() for doc in docs],
        "file": atlas,
    }
    context.outputs["lineage"].write_text(json.dumps(receipt, indent=2) + "\n")
