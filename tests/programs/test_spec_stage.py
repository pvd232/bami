"""Exercise both BAMI proofs in a declared VIPER worker and a fresh reader."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import viper

_ROOT = Path(__file__).resolve().parents[2]
_VIPER_SRC = Path(viper.__file__).resolve().parents[1]

_STAGE = """
import json
from fractions import Fraction

import numpy as np
from bami.diagnostics.cell_retention import cell_retention
from bami.diagnostics.population_rate import population_rate
from viper import execution, metrics
from viper.authoring import input, plan, stage
from viper.config import BuildConfig
from viper.outputs import output
from viper.roles import DataRole
from viper.stages import StageContext, build


@build(config=BuildConfig)
def measure_retention(context: StageContext[BuildConfig]) -> None:
    cells = json.loads(context.input_file("cells").read_bytes())
    controls = np.array(cells["controls"], dtype=bool)
    passed = np.array(cells["passed"], dtype=bool)
    try:
        context.metrics[population_rate].log(2 / 3)
    except metrics.MetricError:
        pass
    else:
        raise AssertionError("a logged value bypassed the proof-bound calculation")
    selection = context.metrics[cell_retention].evaluate(
        controls, passed, epoch=1, step=2, require_certified=True
    )
    kept = int(np.count_nonzero((~controls) | passed))
    rate = context.metrics[population_rate].evaluate(
        kept, int(controls.size), epoch=1, step=3, require_certified=True
    )
    assert selection.exact("retention") == rate.exact("value") == Fraction(2, 3)
    context.outputs["references"].write_text(
        json.dumps([selection.ref.digest, rate.ref.digest])
    )


if __name__ == "__main__":
    task = stage(
        measure_retention,
        stage_id="select_cells",
        file_access="declared",
        inputs=(input("cells", path="cells.json", data_role=DataRole.TRAIN),),
        outputs={
            "references": output(relative_path="claims.json", data_role=DataRole.TRAIN)
        },
        metrics=(metrics.measure(cell_retention), metrics.measure(population_rate)),
    )
    run = execution.run(plan(stage=task, framework="numpy"))
    assert run.status == "succeeded", str(run.latest_attempt)[-3500:]
"""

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
    for name in (
        "scripts/paper_metrics.py",
        "pyproject.toml",
        "uv.lock",
        "lean/lakefile.toml",
        "lean/lake-manifest.json",
        "lean/lean-toolchain",
        "lean/Bami/Metrics/CellRetention.lean",
        "lean/Bami/Metrics/PopulationRate.lean",
        "lean/ExportCellRetention.lean",
        "src/bami/__init__.py",
        "src/bami/proofs.py",
        "src/bami/diagnostics/cell_retention.py",
        "src/bami/diagnostics/population_rate.py",
    ):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(_ROOT / name, target)
    (tmp_path / "viper.toml").write_text("[workspace]\nschema_version = 2\n")
    (tmp_path / ".gitignore").write_text(".viper/\n__pycache__/\nlean/.lake/\n*.html\n")
    (tmp_path / "cells.json").write_text(
        '{"controls":[true,true,false],"passed":[true,false,false]}'
    )
    (tmp_path / "measure.py").write_text(_STAGE)
    (tmp_path / "reader.py").write_text(_READER)
    for args in (
        ("init", "-q"),
        ("config", "user.name", "BAMI Test"),
        ("config", "user.email", "bami@example.com"),
        ("remote", "add", "origin", "https://github.com/example/bami-stage"),
        ("add", "."),
        ("commit", "-qm", "Run declared retention metrics"),
    ):
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)
    source = os.pathsep.join(map(str, (tmp_path / "src", _VIPER_SRC)))
    for command in (("measure.py",), ("reader.py", "render"), ("reader.py", "verify")):
        run = subprocess.run(
            [sys.executable, *command],
            check=False,
            cwd=tmp_path,
            env={**os.environ, "PYTHONPATH": source},
            text=True,
            capture_output=True,
        )
        assert run.returncode == 0, run.stdout + run.stderr
