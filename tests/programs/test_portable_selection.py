"""PM-05 source, membership and exact representation checks for the private fit."""

import csv
import os
import struct
import tarfile
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pytest

from bami.diagnostics.portable_selection import (
    ASSIGNMENTS,
    FIT,
    PAIRS,
    PINS,
    TENSOR,
    Panel,
    enumerate_entries,
    lean_decision,
    producer,
    recover_panel,
    verify_selection,
)


@pytest.fixture(scope="module")
def inputs() -> Path:
    """Locate the private inputs supplied separately to the acceptance run."""
    return Path(os.environ["BAMI_PORTABLE_INPUTS"])


@pytest.fixture(scope="module")
def panel(inputs: Path) -> Panel:
    """Recover the original fit and every eligible restart comparison."""
    return recover_panel(inputs)


def _reject(inputs: Path, proposed: Panel) -> None:
    with pytest.raises(ValueError, match="source or ordered membership"):
        verify_selection(inputs, proposed)
    assert lean_decision(inputs, proposed) is False


def _change_group(panel: Panel, group: tuple[int, ...]) -> Panel:
    key, groups = panel.entries[0]
    return replace(panel, entries=((key, (group, *groups[1:])), *panel.entries[1:]))


def test_recover_all_groups(inputs: Path, panel: Panel) -> None:
    # Independently read NPY payloads as bytes after their versioned headers.
    """Read original NPY words and reconstruct every matching row in source order."""
    with ZipFile(inputs / FIT) as archive:

        def payload(name: str) -> bytes:
            raw = archive.read(name + ".npy")
            assert raw[:8] == b"\x93NUMPY\x01\x00"
            return raw[10 + int.from_bytes(raw[8:10], "little") :]

        labels = struct.unpack("<360i", payload(ASSIGNMENTS))
        bits = payload(TENSOR)
        genes = payload("gene_ids")
    assert panel.genes == tuple(
        genes[i : i + 60].decode("utf-32-le").rstrip("\0")
        for i in range(0, len(genes), 60)
    )
    assert labels == panel.labels and len(bits) == 360 * 8000
    assert all(
        bits[i * 8000 : (i + 1) * 8000] == row for i, row in enumerate(panel.bits)
    )
    with (inputs / PAIRS).open(newline="") as stream:
        pairs = tuple(
            (int(row["program_a"]), int(row["program_b"]))
            for row in csv.DictReader(stream)
        )
    assert panel.pairs == pairs and len(set(pairs)) == 51
    expected = {}
    for a, b in pairs:
        for r in range(1, 13):
            for s in range(r + 1, 13):
                groups = tuple(
                    tuple(i for i in range((t - 1) * 30, t * 30) if labels[i] == label)
                    for t, label in ((r, a), (r, b), (s, a), (s, b))
                )
                if all(groups):
                    expected[a, b, r, s] = groups
    assert len(expected) == 1978
    assert tuple(expected.items()) == panel.entries
    assert expected[13, 15, 5, 6] == ((133, 146), (127, 147), (167,), (179,))
    assert verify_selection(inputs, panel) == panel
    assert lean_decision(inputs, panel)


def test_wrong_assignment(inputs: Path, panel: Panel) -> None:
    # Every assignment is part of the original source.
    """Reject a changed cluster label even if the selected keys survive."""
    _reject(
        inputs, replace(panel, labels=((panel.labels[0] + 1) % 30, *panel.labels[1:]))
    )


def test_missing_member(inputs: Path, panel: Panel) -> None:
    """Reject a shortened candidate group."""
    group = panel.entries[0][1][0]
    assert len(group) == 2
    _reject(inputs, _change_group(panel, group[:1]))


def test_duplicate_member(inputs: Path, panel: Panel) -> None:
    """Reject the same source position appearing twice in a group."""
    first = panel.entries[0][1][0][0]
    _reject(inputs, _change_group(panel, (first, first)))


def test_reordered_gene(inputs: Path, panel: Panel) -> None:
    """Preserve the order of the original coordinate labels."""
    _reject(
        inputs, replace(panel, genes=(panel.genes[1], panel.genes[0], *panel.genes[2:]))
    )


def test_renormalized_mean(inputs: Path, panel: Panel) -> None:
    """Reject a normalization that changes the statistic."""
    i, j = panel.entries[0][1][0]
    rows = list(panel.bits)
    mean = (
        np.frombuffer(rows[i] + rows[j], dtype="<f4")
        .reshape(2, 2000)
        .mean(axis=0, dtype=np.float64)
    )
    assert 0 < np.linalg.norm(mean) < 1
    # Keep identities and denominator unchanged, replace the mean by a unit vector.
    rows[i] = rows[j] = (mean / np.linalg.norm(mean)).astype("<f4").tobytes()
    _reject(inputs, replace(panel, bits=tuple(rows)))


def test_absence_and_distinct_equal_rows(
    panel: Panel, inputs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exclude absent programs and preserve separate identities for equal rows."""
    labels = (1, 1, 2, 1, 1, 1, 1, 2, 2)
    pairs = ((1, 2),)
    assert enumerate_entries(labels, pairs, 3) == (
        ((1, 2, 1, 3), ((0, 1), (2,), (6,), (7, 8))),
    )
    i, j = panel.entries[0][1][0]
    rows = list(panel.bits)
    rows[j] = rows[i]
    synthetic = replace(panel, bits=tuple(rows))

    # Substitute the source only in this isolated equal-value control.
    def synthetic_panel(_: Path) -> Panel:
        return synthetic

    monkeypatch.setattr(
        "bami.diagnostics.portable_selection.recover_panel", synthetic_panel
    )
    assert verify_selection(inputs, synthetic) == synthetic
    assert lean_decision(inputs, synthetic)
    _reject(inputs, _change_group(synthetic, (j, i)))


def test_duplicate_key_replaces_missing(inputs: Path, panel: Panel) -> None:
    """Reject a duplicate comparison that hides an omitted key."""
    _reject(inputs, replace(panel, entries=(panel.entries[1], *panel.entries[1:])))


@pytest.mark.parametrize("filename", list(PINS))
def test_bad_digest(
    inputs: Path, filename: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Require the pinned bytes of every input and publication record."""
    original = Path.read_bytes

    def altered(path: Path) -> bytes:
        data = original(path)
        return data + b"x" if path == inputs / filename else data

    monkeypatch.setattr(Path, "read_bytes", altered)
    with pytest.raises(ValueError, match="digest mismatch"):
        recover_panel(inputs)


@pytest.mark.parametrize("suffix", [".yaml", ".json"])
def test_corrupt_producer(inputs: Path, tmp_path: Path, suffix: str) -> None:
    """Reject altered attempt and publication records before extracting rows."""
    with (
        tarfile.open(inputs / "fit-metadata.tgz") as original,
        tarfile.open(tmp_path / "fit-metadata.tgz", "w:gz") as changed,
    ):
        for member in original:
            stream = original.extractfile(member)
            assert stream is not None
            data = stream.read()
            if member.name.endswith(suffix):
                data = bytes([data[0] ^ 1]) + data[1:]
            changed.addfile(member, BytesIO(data))
    with pytest.raises(ValueError, match="digest mismatch"):
        producer(tmp_path, (inputs / FIT).read_bytes())


def test_inventory_rejects_substituted_payload(inputs: Path) -> None:
    """Require the inventory to describe the supplied artifact bytes."""
    raw = (inputs / FIT).read_bytes()
    with pytest.raises(ValueError, match="inventory mismatch"):
        producer(inputs, bytes([raw[0] ^ 1]) + raw[1:])


def test_changed_word(inputs: Path, panel: Panel) -> None:
    """Reject a changed binary32 word in a source row."""
    rows = list(panel.bits)
    i = panel.entries[0][1][0][0]
    rows[i] = bytes([rows[i][0] ^ 1]) + rows[i][1:]
    _reject(inputs, replace(panel, bits=tuple(rows)))


def test_out_of_bounds(inputs: Path, panel: Panel) -> None:
    """Reject a flat row address beyond the candidate tensor."""
    _reject(inputs, _change_group(panel, (360,)))


def test_stale_identity(inputs: Path, panel: Panel) -> None:
    """Reject a projection under a different interpretation of the source."""
    _reject(
        inputs,
        replace(panel, identity=panel.identity.replace("mean-axis0-no-rescale", "l2")),
    )


def test_viper_project_and_replay(
    inputs: Path, panel: Panel, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise actual W1 projection, then corrupt one local member on the wire."""
    import importlib
    import json

    from bami.diagnostics.portable_projection import check_viper
    from bami.diagnostics.portable_selection import canonical

    api = importlib.import_module("viper._portable_projection")
    checker = Path(os.environ["VIPER_CHECKER"])
    pin = os.environ["VIPER_CHECKER_SHA256"]
    result = check_viper(inputs, checker, pin)
    assert result["panel_sha256"] == panel.fingerprint()
    assert result["bindings"] == 7912 and result["groups"] == 145
    original = api.verify_projection

    def truncate(
        bound: object, artifact: bytes, selection: object, reply: bytes
    ) -> object:
        data = json.loads(reply)
        assert len(data["groups"][0]) == 2
        data["groups"][0].pop()
        return original(bound, artifact, selection, canonical(data) + b"\n")

    monkeypatch.setattr(api, "verify_projection", truncate)
    with pytest.raises(api.VerificationError, match="rejected by Lean"):
        check_viper(inputs, checker, pin)
