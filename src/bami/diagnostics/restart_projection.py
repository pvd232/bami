"""Cross-check the private enumeration against a separately built VIPER projection."""

import json
import struct
from pathlib import Path

from bami.diagnostics.restart_panel import (
    ARTIFACT,
    ASSIGNMENTS,
    FIT,
    OUTPUT,
    PINS,
    PUBLICATION,
    RUN,
    STAGE,
    TENSOR,
    digest,
    producer,
    recover_panel,
)


def check_viper(
    inputs: Path, checker: Path, checker_sha256: str
) -> dict[str, str | int]:
    """Measure agreement only. External PROJ-01 acceptance belongs to the controller."""
    from viper import diagnostics

    from bami.diagnostics import saved_fit

    panel = recover_panel(inputs)
    artifact = (inputs / FIT).read_bytes()
    inventory_hash, inventory = producer(inputs, artifact)
    if (
        digest(artifact) != PINS[FIT]
        or digest(inventory) != PUBLICATION
        or inventory_hash != json.loads(panel.identity)["inventory_sha256"]
    ):
        raise ValueError("projection source changed")
    source = saved_fit.diagnostics.source(
        saved_fit.ROOT,
        run_root=saved_fit.RUN_ROOT,
        run=RUN,
        attempt=1,
        stage=STAGE,
        output=OUTPUT,
        declaration=saved_fit.BANK,
        identity=saved_fit.FIT,
    )
    if source.declaration.path != ARTIFACT or source.identity.sha256 != PINS[FIT]:
        raise ValueError("producer declaration mismatch")
    options = {
        "interpretation": "tensor-v1",
        "axis_field": "gene_ids",
        "label_field": ASSIGNMENTS,
        "value_field": TENSOR,
        "axis": panel.genes,
        "shape": (12, 30, 2000),
        "label_dtype": "<i4",
        "labels_sha256": digest(struct.pack("<360i", *panel.labels)),
        "values_sha256": digest(b"".join(panel.bits)),
    }
    # One checked projection per distinct group. Keep every call and role in uses.
    uses = [
        (restart - 1, label, group)
        for (a, b, r, s), groups in panel.entries
        for (restart, label), group in zip(
            ((r, a), (r, b), (s, a), (s, b)), groups, strict=True
        )
    ]
    indices = {
        q: i for i, q in enumerate(dict.fromkeys((r, label) for r, label, _ in uses))
    }
    replay, wire = diagnostics.project_tensor(
        source,
        artifact,
        inventory=inventory,
        checker=checker,
        checker_sha256=checker_sha256,
        selections=tuple((r + 1, label) for r, label in indices),
        **options,
    )
    if replay.axis != panel.genes or len(replay.groups) != len(indices):
        raise ValueError("projection header or replay mismatch")
    for r, label, group in uses:
        pos = indices[r, label]
        if len(replay.groups[pos]) != len(group):
            raise ValueError("projection count mismatch")
        for local, flat in enumerate(group):
            member = replay.read(pos, local)
            if (member.restart, member.column, member.label) != (
                r,
                flat % 30,
                label,
            ) or struct.pack("<2000I", *member.words) != panel.bits[flat]:
                raise ValueError("projection row or word mismatch")
    return {
        "projection_sha256": digest(wire),
        "checker_sha256": checker_sha256,
        "pin_sha256": replay.identity,
        "groups": len(indices),
        "bindings": len(uses),
        "panel_sha256": panel.fingerprint(),
        "PROJ-01": "external receipt required",
    }
