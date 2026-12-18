"""Require exact document bytes and an independently selected measurement."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from viper import metrics, publication
from viper.evidence import VerificationError
from viper.ontology import Result

from bami.diagnostics.cell_retention import cell_retention

type Measurement = tuple[Result, bytes]


@pytest.fixture
def measured(published) -> Measurement:
    result = published["cell_retention"]
    return result, publication.document(computation=cell_retention, result=result)


def test_document_rejects_changed_bytes(measured: Measurement) -> None:
    """Catch altered numbers, decorative SVG edits and changed evidence."""
    result, content = measured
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


def test_same_values_distinct_occurrences(
    measured: Measurement, tmp_path, monkeypatch
) -> None:
    """Bind each claim to the expected occurrence even with identical inputs."""
    from viper.catalog import Catalog

    from bami.diagnostics.synthetic import record

    result, content = measured
    second = tmp_path / "second"
    second.mkdir()
    record(second)
    monkeypatch.chdir(second)
    (item,) = (
        r for r in Catalog().measurements().items if r.metric_id == "cell_retention"
    )
    other = metrics.load(item.citation)
    assert other.fields == result.fields and other.ref != result.ref
    assert publication.document(computation=cell_retention, result=other) != content
    with pytest.raises(VerificationError, match="document differs"):
        publication.verify(content, computation=cell_retention, result=other)


def test_expected_reference_in_fresh_process(measured: Measurement) -> None:
    """Pass the original reference separately from the submitted HTML."""
    result, content = measured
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
