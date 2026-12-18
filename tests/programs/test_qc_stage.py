"""Exercise the whole QC method in a declared VIPER worker and a fresh reader."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import h5py
import viper

_ROOT = Path(__file__).resolve().parents[2]
_VIPER_SRC = Path(viper.__file__).resolve().parents[1]

_STAGE = """
from bami.data.qc import select_cells, CellQcConfig
from bami.diagnostics.cell_retention import cell_retention
from viper import execution, metrics
from viper.authoring import input, plan, stage
from viper.outputs import output
from viper.roles import DataRole

if __name__ == "__main__":
    task = stage(
        select_cells, stage_id="select_cells",
        config=CellQcConfig(chunk_size=2),
        inputs=(input("atlas", path="atlas.h5ad", data_role=DataRole.TRAIN),),
        outputs={"cell_qc": output(relative_path="cell_qc.json", data_role=DataRole.TRAIN)},
        metrics=(metrics.measure(cell_retention),),
    )
    run = execution.run(plan(stage=task, framework="numpy"))
    assert run.status == "succeeded", str(run.latest_attempt)[-3500:]
"""
_READER = """
import json
from fractions import Fraction
from viper.catalog import Catalog
from viper import metrics
from bami.data.qc import qc_for_retention
item, = Catalog().measurements().items
rate = metrics.load(item.citation)
assert rate.exact("retention") == Fraction(3, 4)
result = qc_for_retention(item.citation)
assert result.passes_qc.tolist() == [True, True, False, False]
assert result.is_control.tolist() == [True, True, True, False]
assert json.loads(result.selection)["qc_cell_indices"] == [0, 1, 3]
"""


def test_qc_stage(tmp_path: Path) -> None:
    """Reopen QC in a fresh process through its retention citation."""
    for name in (
        "src/bami/data/qc.py",
        "src/bami/data/atlas.py",
        "src/bami/data/fast_h5ad.py",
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
    with h5py.File(tmp_path / "atlas.h5ad", "w") as atlas:
        atlas["X"] = [[10], [10], [500], [500]]
        atlas["obs/_index"] = [b"a", b"b", b"c", b"d"]
        atlas["obs/gene"] = [b"non-targeting"] * 3 + [b"perturbed"]
        atlas["var/_index"] = [b"gene"]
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
    for command in (("measure.py",), ("reader.py",)):
        run = subprocess.run(
            [sys.executable, *command],
            check=False,
            cwd=tmp_path,
            env={**os.environ, "PYTHONPATH": source},
            text=True,
            capture_output=True,
        )
        assert run.returncode == 0, run.stdout + run.stderr
