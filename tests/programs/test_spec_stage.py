"""Exercise both BAMI proofs in a declared VIPER worker and a fresh reader."""

import os
import subprocess
import sys
from pathlib import Path

import viper

_VIPER_SRC = Path(viper.__file__).resolve().parents[1]

_READER = """
from fractions import Fraction
from pathlib import Path
import sys

import pytest
from bami.diagnostics.cell_retention import cell_retention
from bami.diagnostics.population_rate import population_rate
from viper import metrics, publication
from viper.catalog import Catalog
from viper.evidence import VerificationError

entries = Catalog().measurements().items
assert len(entries) == 2
by_id = {item.metric_id: item for item in entries}
for fn, field, step in (
    (cell_retention, "retention", 2),
    (population_rate, "value", 3),
):
    item = by_id[fn.__name__]
    assert item.stage_id == "select_cells"
    result = metrics.load(item.citation)
    assert (result.metric_id, result.epoch, result.step) == (fn.__name__, 1, step)
    assert result.status == "certified"
    assert result.exact(field) == Fraction(2, 3)
    report = Path(fn.__name__ + ".html")
    if sys.argv[1] == "render":
        report.write_bytes(publication.document(computation=fn, result=result))
    else:
        original = report.read_bytes()
        assert result.ref.digest.encode() in original
        assert b"2/3" in original
        assert publication.verify(original, computation=fn, result=result)
        with pytest.raises(VerificationError):
            publication.verify(original.replace(b"2/3", b"1/3"), computation=fn, result=result)
        other = population_rate if fn is cell_retention else cell_retention
        with pytest.raises(VerificationError):
            publication.verify(original, computation=other, result=result)

if sys.argv[1] == "verify":
    from scripts.paper_metrics import retention_result
    selected = by_id["cell_retention"]
    assert retention_result(run=selected.run_id, result=None).ref == selected.citation
"""


def test_spec_stage(tmp_path: Path) -> None:
    """Reopen the committed stage's exact measurements through the catalog."""
    from bami.diagnostics.synthetic import record

    record(tmp_path, _READER)
    source = os.pathsep.join(map(str, (tmp_path / "src", _VIPER_SRC)))
    for command in (("reader.py", "render"), ("reader.py", "verify")):
        run = subprocess.run(
            [sys.executable, *command],
            check=False,
            cwd=tmp_path,
            env={**os.environ, "PYTHONPATH": source},
            text=True,
            capture_output=True,
        )
        assert run.returncode == 0, run.stdout + run.stderr
