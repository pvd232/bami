"""Bind the recovered reference run to one independently verified diagnostic."""

from __future__ import annotations

import json
from pathlib import Path

import yaml
from viper import diagnostics
from viper.metrics import measure
from viper.outputs import EntitySpec, output
from viper.references import FileIdentity
from viper.roles import DataRole

from bami.diagnostics.center_cosine import cosine_similarity
from bami.programs import load_gene_program_bank

ROOT = Path(__file__).resolve().parents[3]
RUN = "01M9T4BSFRVMK5YZMV0935DDT6"
RUN_ROOT = f"experiments/bami_preparation/runs/baseline/{RUN}"
STAGE = "fit_control_programs"
OUTPUT = "control_programs"
INVENTORY = "cf1cdc8b654240d717201594e0d8cd8264a4b98928f4dfc3b9a62c04af5cf763"
PUBLICATION = "2b4b543037363aa0a04f6d4f679ac3a3722782e57a365de60593fc93a4f00b14"
ATTEMPT = "38147299d60b6e771282a704727fe9e42a2d21115a59bdcd4bf6e7d77231004f"
FIT = FileIdentity(
    bytes=4863170,
    sha256="04a3cd33a7e4d409ed10d66f0ad3925ede0381767a97bf8a5aea0205673b5acf",
)

BANK = output(
    relative_path="control_programs.npz",
    data_role=DataRole.TRAIN,
    loader=load_gene_program_bank,
    entity=EntitySpec(
        bank_type="GeneProgramBank",
        value_type="GeneProgram",
        shared_field="gene_ids",
        key_field="retained_cluster_ids",
        row_field="programs",
    ),
)


def _pinned(path: Path, sha: str) -> bytes:
    """Authenticate the original ownership record before interpreting it."""
    raw = path.read_bytes()
    if FileIdentity.from_bytes(raw).sha256 != sha:
        raise ValueError("saved producer record digest mismatch")
    return raw


def recover(directory: Path) -> tuple[diagnostics.EntitySource, FileIdentity, Path]:
    """Cross-check the original stage snapshot, publication and recovered payload."""
    gpu = directory / "gpu"
    attempt = yaml.safe_load(
        _pinned(gpu / RUN_ROOT / "attempts/1/resolved.yaml", ATTEMPT)
    )
    (stage,) = [s for s in attempt["resolved_stages"] if s["stage_id"] == STAGE]
    (job,) = (gpu / ".viper/publications").glob(f"*/jobs/{INVENTORY}.json")
    raw = _pinned(job, PUBLICATION)
    publication = json.loads(raw)
    inventory = publication["inventory"]
    (copy,) = publication["copies"]
    producer = diagnostics.source(
        ROOT,
        run_root=RUN_ROOT,
        run=RUN,
        attempt=1,
        stage=STAGE,
        output=OUTPUT,
        declaration=BANK,
        identity=FIT,
    )
    expected = {"path": producer.declaration.path, **FIT.model_dump()}
    files = inventory["source_files"]
    if (
        attempt["attempt_id"] != 1
        or attempt["status"] != "succeeded"
        or publication["status"] != "complete"
        or stage["snapshot"] != inventory["source"]
        or stage["snapshot"]["commit"] != copy["published"]["revision"]
        or expected not in files
        or files != copy["expected"]["files"]
        or not any(
            item["path"] == stage["resolved_spec"]["path"]
            and item["sha256"] == stage["resolved_spec"]["sha256"]
            and item["bytes"] == stage["resolved_spec"]["bytes"]
            for item in files
        )
    ):
        raise ValueError("saved fit lacks matching producer evidence")
    path = directory / "stages" / STAGE / OUTPUT / "control_programs.npz"
    if FileIdentity.from_bytes(path.read_bytes()) != FIT:
        raise ValueError("saved fit digest mismatch")
    return producer, FileIdentity.from_bytes(raw), path


def diagnostic_plan(
    directory: Path,
    checker: FileIdentity,
    policy: diagnostics.Policy = "bitwise",
    repetitions: int = 1,
) -> tuple[diagnostics.DiagnosticPlan, Path]:
    """Derive the expected pair independently of all saved measurements."""
    producer, inventory, path = recover(directory)
    calls = tuple(
        diagnostics.Invocation(
            field="center_cosine" if i == 0 else f"repeat_{i}",
            request=(("left", 13), ("right", 15)),
        )
        for i in range(repetitions)
    )
    return diagnostics.plan(
        ROOT,
        producer=producer,
        inventory=inventory,
        metric=measure(cosine_similarity),
        checker=checker,
        calls=calls,
        policy=policy,
        domain="zero_norm",
    ), path
