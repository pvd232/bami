"""Bind the recovered reference run to one independently verified diagnostic."""

from __future__ import annotations

import json
from hashlib import sha256
from io import BytesIO
from itertools import combinations
from pathlib import Path

import numpy as np
import yaml
from viper import diagnostics
from viper.metrics import measure
from viper.outputs import EntitySpec, output
from viper.roles import DataRole

from bami.diagnostics.center_cosine import cosine_similarity
from bami.diagnostics.checked_cosine import checked_cosine
from bami.diagnostics.checker import BINARY, checker_pin
from bami.programs import load_gene_program_bank

RUN = "01M9T4BSFRVMK5YZMV0935DDT6"
RUN_ROOT = f"experiments/bami_preparation/runs/baseline/{RUN}"
STAGE = "fit_control_programs"
OUTPUT = "control_programs"
INVENTORY = "cf1cdc8b654240d717201594e0d8cd8264a4b98928f4dfc3b9a62c04af5cf763"
PUBLICATION = "2b4b543037363aa0a04f6d4f679ac3a3722782e57a365de60593fc93a4f00b14"
ATTEMPT = "38147299d60b6e771282a704727fe9e42a2d21115a59bdcd4bf6e7d77231004f"
FIT = (4863170, "04a3cd33a7e4d409ed10d66f0ad3925ede0381767a97bf8a5aea0205673b5acf")

BANK = output(
    relative_path="control_programs.npz",
    data_role=DataRole.TRAIN,
    loader=load_gene_program_bank,
    entity=EntitySpec(
        profile="control-fit/v1",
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
    if sha256(raw).hexdigest() != sha:
        raise ValueError("saved producer record digest mismatch")
    return raw


def recover(
    directory: Path,
) -> tuple[diagnostics.EntitySource, bytes, Path, bytes]:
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
    path = directory / "stages" / STAGE / OUTPUT / "control_programs.npz"
    payload = path.read_bytes()
    if (len(payload), sha256(payload).hexdigest()) != FIT:
        raise ValueError("saved fit digest mismatch")
    producer = diagnostics.source(
        run_root=RUN_ROOT,
        run=RUN,
        attempt=1,
        stage=STAGE,
        output=OUTPUT,
        declaration=BANK,
        artifact=payload,
    )
    expected = {"path": producer.declaration.path, "bytes": FIT[0], "sha256": FIT[1]}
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
    return producer, raw, path, payload


def diagnostic_plan(
    directory: Path,
    policy: diagnostics.Policy = "bitwise",
    repetitions: int = 1,
    *,
    all_pairs: bool = False,
) -> tuple[diagnostics.DiagnosticPlan, Path]:
    """Freeze one pair or every distinct pair in authenticated source order."""
    if repetitions < 1:
        raise ValueError("Expected a positive repetition count")
    producer, inventory, path, payload = recover(directory)
    pairs: tuple[tuple[int, int], ...] = ((13, 15),)
    if all_pairs:
        with np.load(BytesIO(payload)) as fit:
            keys: list[int] = fit["retained_cluster_ids"].tolist()
        pairs = tuple(combinations(keys, 2))
    calls = tuple(
        diagnostics.Invocation(
            field=(f"cosine_{left}_{right}" if all_pairs else "center_cosine")
            + (f"_repeat_{i}" if i else ""),
            request=(("left", left), ("right", right)),
        )
        for i in range(repetitions)
        for left, right in pairs
    )
    metric = checked_cosine if policy == "checked_cosine" else cosine_similarity
    plan = diagnostics.plan(
        producer=producer,
        inventory=inventory,
        metric=measure(metric),
        checker=BINARY,
        calls=calls,
        policy=policy,
        domain="zero_norm",
    )
    # The archived study approves the checker independently of the local path.
    if (plan.checker_bytes, plan.checker_sha256) != checker_pin():
        raise ValueError("saved fit checker differs from the approved platform build")
    return plan, path
