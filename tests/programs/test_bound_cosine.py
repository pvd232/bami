"""Verify the recovered fit and two distinct claims about its retained centers."""

from __future__ import annotations

import os
import runpy
import struct
import sys
import tarfile
import xml.etree.ElementTree as ET
from hashlib import sha256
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
from viper.artifact_values import _FileObject
from viper.evidence import VerificationError
from viper.references import _FileIdentity

from bami.diagnostics import saved_fit
from bami.diagnostics.center_cosine import cosine_similarity
from bami.diagnostics.checked_cosine import checked_cosine
from bami.diagnostics.checker import BINARY, checker_pin
from bami.diagnostics.saved_fit import FIT, diagnostic_plan, recover
from bami.programs import GeneProgram

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def saved() -> tuple[Path, Path, _FileIdentity]:
    """The offline integration target requires an actual run and a built checker."""
    folder = Path(os.environ["BAMI_SAVED_RUN"])
    size, sha = checker_pin()
    return folder, BINARY, _FileIdentity(bytes=size, sha256=sha)


def test_saved_source_rejects_checker_substitution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Bind the original fit and reject a different local checker at planning."""
    if "BAMI_PORTABLE_INPUTS" not in os.environ:
        pytest.skip("set BAMI_PORTABLE_INPUTS to the archived reference directory")
    inputs = Path(os.environ["BAMI_PORTABLE_INPUTS"])
    with tarfile.open(inputs / "fit-metadata.tgz") as archive:
        archive.extractall(tmp_path, filter="data")
    target = (
        tmp_path
        / "stages"
        / saved_fit.STAGE
        / saved_fit.OUTPUT
        / "control_programs.npz"
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((inputs / "control_programs.npz").read_bytes())
    source, inventory, _, _ = recover(tmp_path)
    assert (source.artifact_bytes, source.artifact_sha256) == FIT
    assert sha256(inventory).hexdigest() == saved_fit.PUBLICATION
    replacement = tmp_path / "alternate-checker"
    replacement.write_bytes(b"unapproved checker")
    monkeypatch.setattr(saved_fit, "BINARY", replacement)
    with pytest.raises(ValueError, match="approved platform build"):
        diagnostic_plan(tmp_path)


def test_saved_center_cosine(
    saved: tuple[Path, Path, _FileIdentity], tmp_path: Path
) -> None:
    """Recover the original field after two authorized worker executions."""
    folder, binary, _ = saved
    plan, path = diagnostic_plan(folder, repetitions=3)
    assert (plan.source.artifact_bytes, plan.source.artifact_sha256) == FIT
    origin = d.new_origin("inspect_control_programs")
    ref = d.execute(plan, artifact=path, binary=binary, origin=origin, store=tmp_path)
    saved_ref = d.ArtifactRef.model_validate_json(ref.model_dump_json())
    reloaded = d.reload(plan, saved_ref, artifact=path, binary=binary, store=tmp_path)
    assert reloaded.measurement.observations[0].field == "center_cosine"
    selected = reloaded.select("center_cosine")
    assert selected == ref.select(0).select("center_cosine")
    proof = d.receipt(ref, store=tmp_path)
    assert (
        reloaded.measurement.observations[0].ordinal
        == reloaded.verification.observations[0].ordinal
        == 0
    )
    assert reloaded.measurement.origin == origin and reloaded.plan.source == plan.source
    with pytest.raises(KeyError):
        reloaded.select("mean_cosine")
    assert [f.ordinal for f in reloaded.measurement.observations] == [0, 1, 2]
    assert proof.authorization.measurement != proof.authorization.verification
    for row, other in zip(
        reloaded.measurement.observations,
        reloaded.verification.observations,
        strict=True,
    ):
        assert row.binding == other.binding == (("left", 13, 7), ("right", 15, 8))
        assert row.outcome == other.outcome
        assert reloaded.measurement.execution == proof.authorization.measurement
        assert row.outcome.value == pytest.approx(0.8998083548180011, rel=0, abs=1e-12)
    assert reloaded.measurement.origin == origin
    assert reloaded.measurement.source == reloaded.verification.source == plan.source


def test_reject_wrong_component(
    saved: tuple[Path, Path, _FileIdentity], tmp_path: Path
) -> None:
    """Reversing a pair preserves its cosine and violates its original assignment."""
    folder, binary, _ = saved
    plan, path = diagnostic_plan(folder, repetitions=2)
    ref = d.execute(
        plan,
        artifact=path,
        binary=binary,
        origin=d.new_origin("inspect_control_programs"),
        store=tmp_path,
    )
    record = d.reload(plan, ref, artifact=path, binary=binary, store=tmp_path)
    proof = d.receipt(ref, store=tmp_path)
    original = (tmp_path / proof.authorization.origin.file).read_bytes()
    first, second = record.measurement.observations
    duplicate = first.model_copy(update={"ordinal": 1})
    for rows in ((duplicate, second), (second, first)):
        measurement = record.measurement.model_copy(update={"observations": rows})
        forged = record.model_copy(update={"measurement": measurement})
        raw = forged.model_dump_json().encode()
        (tmp_path / proof.authorization.origin.file).write_bytes(raw)
        with pytest.raises(VerificationError, match="file changed"):
            d.reload(plan, ref, artifact=path, binary=binary, store=tmp_path)
    (tmp_path / proof.authorization.origin.file).write_bytes(original)
    reverse = d.Invocation(field="center_cosine", request=(("left", 15), ("right", 13)))
    changed_plan = plan.model_copy(update={"calls": (reverse, plan.calls[1])})
    with pytest.raises(VerificationError, match="diagnostic binding"):
        d.reload(changed_plan, ref, artifact=path, binary=binary, store=tmp_path)


def test_certified_bank(saved: tuple[Path, Path, _FileIdentity]) -> None:
    """Full support needs all 19 keys. The pair alone remains a valid partial batch."""
    folder, binary, pin = saved
    source, _, _, raw = recover(folder)
    file = _FileObject(source._identity(), lambda: BytesIO(raw))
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


@pytest.mark.parametrize("policy", ("bitwise", "checked_cosine"))
def test_all_pairs_report(
    saved: tuple[Path, Path, _FileIdentity],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    policy: d.Policy,
) -> None:
    """Match the plot to the original rows and each policy's reference bits."""
    folder, binary, _ = saved
    script = ROOT / "scripts/verify_center_cosine.py"
    portable = policy == "checked_cosine"
    flags = ["--policy", policy] if portable else []
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(script),
            str(folder),
            str(tmp_path),
            "--all-pairs",
            *flags,
        ],
    )
    runpy.run_path(str(script), run_name="__main__")
    (pointer,) = tmp_path.glob("*/reference.json")
    ref = d.ArtifactRef.model_validate_json(pointer.read_bytes())
    plan, path = diagnostic_plan(folder, policy, all_pairs=True)
    assert plan.metric.metric_id == (
        "checked_cosine" if portable else "cosine_similarity"
    )
    assert (
        d.DiagnosticPlan.model_validate_json(
            pointer.with_name("plan.json").read_bytes()
        )
        == plan
    )
    record = d.reload(plan, ref, artifact=path, binary=binary, store=tmp_path)
    svg = ET.parse(pointer.with_name("diagnostic.svg")).getroot()
    proof = d.receipt(ref, store=tmp_path)
    assert svg.attrib["data-execution"] == proof.authorization.measurement
    with np.load(path) as data:
        keys = data["retained_cluster_ids"].tolist()
        rows = data["programs"]
    assert len(record.measurement.observations) == 171
    scores = sha256()
    for ordinal, ((i, j), row, plotted) in enumerate(
        zip(
            combinations(range(len(keys)), 2),
            record.measurement.observations,
            svg.findall("{*}g"),
            strict=True,
        )
    ):
        assert row.binding == (("left", keys[i], i), ("right", keys[j], j))
        assert plotted.attrib["data-ordinal"] == str(ordinal)
        assert (
            plotted.attrib["data-field"] == row.field == f"cosine_{keys[i]}_{keys[j]}"
        )
        value = row.outcome.value
        assert value is not None
        assert plotted.findtext("{*}text[@class='score']") == repr(value)
        if portable:
            scores.update(struct.pack(">d", value))
        else:
            x, y = rows[i].astype(np.float64), rows[j].astype(np.float64)
            expected = float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y)))
            assert struct.pack(">d", value) == struct.pack(">d", expected)
    if portable:
        # Big-endian binary64 words in source-pair order, verified on Linux and macOS.
        assert scores.hexdigest() == (
            "ba6912ba1fcf1a490d6119cfe4101552271a99cd477b4a4a3853115f0c26b42e"
        )


def test_checked_cosine_inputs() -> None:
    """Preserve subnormal weights, signs, axis alignment and zero-norm semantics."""
    tiny = np.array([1, 0], dtype="<u4").view("<f4")
    left = GeneProgram(("a", "b"), tiny)
    tiny.fill(0)
    assert checked_cosine(left, GeneProgram(("a", "b"), -left.weights)) == -1.0
    with pytest.raises(d.ZeroNorm):
        checked_cosine(left, GeneProgram(("a", "b"), tiny))
    with pytest.raises(ValueError, match="unaligned"):
        checked_cosine(left, GeneProgram(("b", "a"), left.weights))


def test_certified_entry(saved: tuple[Path, Path, _FileIdentity]) -> None:
    """Check object identity at metric entry after full-bank certification."""
    folder, binary, _ = saved
    plan, path = diagnostic_plan(folder, repetitions=3)
    with np.load(path) as data:
        genes = tuple(data["gene_ids"].tolist())
        rows = data["programs"]
    programs = [GeneProgram(genes, r) for r in rows]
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
        authorizations=(auth,),
        purpose="measurement",
    )

    observe = er._observe
    observed: dict[int, GeneProgram] = {}

    def capture(slot: MetricInput) -> tuple[tuple[str, ...], bytes]:
        """Keep the identities submitted to Lean."""
        assert slot.row not in observed
        observed[slot.row] = slot.value
        return observe(slot)

    with patch.object(er, "_observe", capture):
        ready = worker._initialize(job)
    call = ready[plan.calls[0].request]
    assert len(observed) == len(rows)
    for arg, i in zip(call.args, (7, 8), strict=True):
        assert (
            arg is observed[i]
            and arg.gene_ids == genes
            and arg.weights.tobytes() == rows[i].tobytes()
        )
    assert call.invoke().value == cosine_similarity(programs[7], programs[8])


def test_altered_checker_rejected(
    saved: tuple[Path, Path, _FileIdentity], tmp_path: Path
) -> None:
    """Reject a changed executable using the committed pin."""
    _, binary, pin = saved
    copy = tmp_path / "probe"
    copy.write_bytes(binary.read_bytes())
    with copy.open("r+b") as stream:
        stream.write(bytes([copy.read_bytes()[0] ^ 1]))
    with pytest.raises(ResolutionError, match="executable"):
        Probe(copy, pin)


def test_repeated_sweeps(
    saved: tuple[Path, Path, _FileIdentity], tmp_path: Path
) -> None:
    """Keep one anchor and distinct observations for successive authorized requests."""
    folder, binary, _ = saved
    plan, path = diagnostic_plan(folder, all_pairs=True)
    with d.session(reuse_workers=True):
        first, second = (
            d.execute(
                plan,
                artifact=path,
                binary=binary,
                origin=d.new_origin("inspect_control_programs"),
                store=tmp_path,
            )
            for _ in range(2)
        )
    left = d.receipt(first, store=tmp_path)
    right = d.receipt(second, store=tmp_path)
    assert left.bitwise_anchor is not None
    assert left.bitwise_anchor == right.bitwise_anchor
    assert left.authorization.origin != right.authorization.origin
    assert (
        len(
            {
                token
                for proof in (left, right)
                for token in (
                    proof.authorization.measurement,
                    proof.authorization.verification,
                )
            }
        )
        == 4
    )
    a, b = d.reload_many(
        plan, (first, second), artifact=path, binary=binary, store=tmp_path
    )
    assert len(a.measurement.observations) == 171
    assert a.measurement.observations == b.measurement.observations
