"""Verify the recovered fit and two distinct claims about its retained centers."""

from __future__ import annotations

import os
import struct
from io import BytesIO
from itertools import combinations
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from viper import _entity_resolution as er
from viper import diagnostics as d
from viper._diagnostic import Authorization, Job, digest
from viper._entity_probe import Probe, ResolutionError
from viper._entity_resolution import EntityWorker, MetricInput
from viper._workers import diagnostic as worker
from viper.artifact_values import FileObject
from viper.evidence import VerificationError
from viper.references import FileIdentity

from bami.diagnostics.center_cosine import cosine_similarity
from bami.diagnostics.saved_fit import FIT, ROOT, diagnostic_plan, recover
from bami.programs import GeneProgram


@pytest.fixture(scope="module")
def saved() -> tuple[Path, Path, FileIdentity]:
    """The offline integration target requires an actual run and a built checker."""
    folder = Path(os.environ["BAMI_SAVED_RUN"])
    binary = Path(os.environ["VIPER_CHECKER"])
    return folder, binary, FileIdentity.from_bytes(binary.read_bytes())


def test_saved_center_cosine(
    saved: tuple[Path, Path, FileIdentity], tmp_path: Path
) -> None:
    """Recover the original field after two authorized worker executions."""
    folder, binary, pin = saved
    plan, path = diagnostic_plan(folder, pin, repetitions=3)
    assert plan.source.identity == FIT
    origin = d.new_origin("inspect_control_programs")
    ref = d.execute(
        plan, root=ROOT, artifact=path, binary=binary, origin=origin, store=tmp_path
    )
    saved_ref = d.DiagnosticRef.model_validate_json(ref.model_dump_json())
    reloaded = d.reload(
        plan, saved_ref, root=ROOT, artifact=path, binary=binary, store=tmp_path
    )
    assert reloaded.fields[0].field == "center_cosine"
    selected = reloaded.select("center_cosine")
    assert selected.measurement.ordinal == selected.verification.ordinal == 0
    assert selected.origin == origin and selected.source == plan.source
    with pytest.raises(KeyError):
        reloaded.select("mean_cosine")
    assert [f.ordinal for f in reloaded.fields] == [0, 1, 2]
    assert ref.authorization.measurement != ref.authorization.verification
    for row, other, field in zip(
        reloaded.measurement.observations,
        reloaded.verification.observations,
        reloaded.fields,
        strict=True,
    ):
        assert row.binding == other.binding == (("left", 13, 7), ("right", 15, 8))
        assert row.outcome == field.outcome == other.outcome
        assert field.execution == ref.authorization.measurement
        assert field.outcome.value == pytest.approx(
            0.8998083548180011, rel=0, abs=1e-12
        )
    assert reloaded.measurement.origin == origin
    assert reloaded.measurement.source == reloaded.verification.source == plan.source


def test_reject_wrong_component(
    saved: tuple[Path, Path, FileIdentity], tmp_path: Path
) -> None:
    """Reversing a pair preserves its cosine and violates its original assignment."""
    folder, binary, pin = saved
    plan, path = diagnostic_plan(folder, pin, repetitions=2)
    ref = d.execute(
        plan,
        root=ROOT,
        artifact=path,
        binary=binary,
        origin=d.new_origin("inspect_control_programs"),
        store=tmp_path,
    )
    record = d.reload(
        plan, ref, root=ROOT, artifact=path, binary=binary, store=tmp_path
    )
    original = (tmp_path / ref.authorization.origin.file).read_bytes()
    first, second = record.fields
    wrong = record.model_copy(
        update={"fields": (first.model_copy(update={"ordinal": 1}), second)}
    )
    for forged in (wrong, record.model_copy(update={"fields": (second, first)})):
        raw = forged.model_dump_json().encode()
        (tmp_path / ref.authorization.origin.file).write_bytes(raw)
        changed = ref.model_copy(update={"identity": FileIdentity.from_bytes(raw)})
        with pytest.raises(VerificationError, match="diagnostic binding"):
            d.reload(
                plan, changed, root=ROOT, artifact=path, binary=binary, store=tmp_path
            )
    (tmp_path / ref.authorization.origin.file).write_bytes(original)
    reverse = d.Invocation(field="center_cosine", request=(("left", 15), ("right", 13)))
    changed_plan = plan.model_copy(update={"calls": (reverse, plan.calls[1])})
    with pytest.raises(VerificationError, match="diagnostic binding"):
        d.reload(
            changed_plan, ref, root=ROOT, artifact=path, binary=binary, store=tmp_path
        )


def test_certified_bank(saved: tuple[Path, Path, FileIdentity]) -> None:
    """Full support needs all 19 keys. The pair alone remains a valid partial batch."""
    folder, binary, pin = saved
    source, _, path = recover(folder)
    raw = path.read_bytes()
    file = FileObject(source.identity, lambda: BytesIO(raw))
    engine = EntityWorker(ROOT, Probe(binary, pin))
    with np.load(BytesIO(raw)) as data:
        keys = data["retained_cluster_ids"].tolist()
        genes = tuple(data["gene_ids"].tolist())
        rows = data["programs"]
    assert len(keys) == 19 and rows.shape == (19, 2000)
    requests = tuple((f"center_{i}", key) for i, key in enumerate(keys))
    lookup = engine.collect(source, file, source, requests)
    assert lookup(999) is None
    for i, key in enumerate(keys):
        value = lookup(key)
        assert value is not None and value.gene_ids == genes
        assert value.weights.tobytes() == rows[i].tobytes()
    with pytest.raises(ResolutionError):
        engine.collect(source, file, source, requests[:-1])
    selected = engine.resolve(source, file, source, (("left", 13), ("right", 15)))
    assert [s.row for s in selected] == [7, 8]


def test_entry_and_all_pairs(saved: tuple[Path, Path, FileIdentity]) -> None:
    """Observe the actual metric entry, then compare every pair to direct NumPy."""
    folder, binary, pin = saved
    plan, path = diagnostic_plan(folder, pin, repetitions=3)
    with np.load(path) as data:
        genes = tuple(data["gene_ids"].tolist())
        rows = data["programs"]
    raw = [r.astype(np.float64) for r in rows]
    programs = [GeneProgram(genes, r) for r in rows]
    for i, j in combinations(range(19), 2):
        x, y = raw[i], raw[j]
        expected = float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y)))
        actual = cosine_similarity(programs[i], programs[j])
        assert struct.pack(">d", actual) == struct.pack(">d", expected)
    # An independent in-process witness observes the same callable and source.

    auth = Authorization(
        origin=d.new_origin("inspect_control_programs"),
        plan=digest(plan),
        measurement="a" * 32,
        verification="b" * 32,
    )
    job = Job(
        root=ROOT,
        path=path,
        binary=binary,
        plan=plan,
        authorization=auth,
        purpose="measurement",
    )

    observe = er._observe
    observed: list[GeneProgram] = []

    def capture(slot: MetricInput) -> tuple[object, ...]:
        """Keep the identities submitted to Lean."""
        observed.append(slot.value)
        return observe(slot)

    with patch.object(er, "_observe", capture):
        ready = worker._initialize(job)
    call = ready[plan.calls[0].request]
    assert len(observed) == 2
    for arg, seen, i in zip(call.args, observed, (7, 8), strict=True):
        assert (
            arg is seen
            and arg.gene_ids == genes
            and arg.weights.tobytes() == rows[i].tobytes()
        )
    assert call.invoke().value == cosine_similarity(programs[7], programs[8])
