"""Require exact document bytes and an independently selected measurement."""

import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest
from viper import metrics, publication
from viper.evidence import VerificationError
from viper.ontology import Result

from bami.diagnostics.cell_retention import cell_retention

type Measurement = tuple[Callable[[], Result], Result, bytes]


@pytest.fixture
def measured(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Measurement:
    monkeypatch.chdir(tmp_path)
    Path("viper.toml").write_text("[workspace]\nschema_version = 2\n")
    controls = np.array([True, True, False])
    passed = np.array([True, False, False])
    plan = metrics.compile(cell_retention, controls, passed)

    def measure() -> Result:
        return metrics.load(metrics.evaluate(plan))

    result = measure()
    content = publication.document(computation=cell_retention, result=result)
    return measure, result, content


def test_document_rejects_changed_bytes(measured: Measurement) -> None:
    """Catch altered numbers, decorative SVG edits and changed evidence."""
    _, result, content = measured
    assert publication.verify(content, computation=cell_retention, result=result)
    for before, after in (
        (b"<td>2/3</td>", b"<td>1/3</td>"),
        (b">2/3</text>", b">1/3</text>"),
        (b"</svg>", b"<circle r='1'/></svg>"),
        (b"matches_rates", b"another_proof"),
        (result.ref.digest.encode(), b"0" * 64),
    ):
        assert before in content
        with pytest.raises(VerificationError, match="document differs"):
            publication.verify(
                content.replace(before, after, 1),
                computation=cell_retention,
                result=result,
            )


def test_same_values_distinct_occurrences(measured: Measurement) -> None:
    """Bind each claim to the expected occurrence even with identical inputs."""
    measure, result, content = measured
    other = measure()
    assert other.fields == result.fields and other.ref != result.ref
    assert publication.document(computation=cell_retention, result=other) != content
    with pytest.raises(VerificationError, match="document differs"):
        publication.verify(content, computation=cell_retention, result=other)


def test_expected_reference_in_fresh_process(measured: Measurement) -> None:
    """Pass the original reference separately from the submitted HTML."""
    _, result, content = measured
    Path("report.html").write_bytes(content)
    code = """
import sys
from pathlib import Path
from bami.diagnostics.cell_retention import cell_retention
from viper import metrics, publication
from viper.ontology import ArtifactRef

result = metrics.load(ArtifactRef(digest=sys.argv[1]))
if not publication.verify(Path("report.html").read_bytes(), computation=cell_retention, result=result):
    raise RuntimeError("fresh process rejected the report")
"""
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
    subprocess.run(
        [sys.executable, "-c", code, result.ref.digest],
        env=env,
        check=True,
    )
