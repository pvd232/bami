"""Exercise the whole QC method in a declared VIPER worker and a fresh reader."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import anndata as ad
import h5py
import numpy as np
import viper

_ROOT = Path(__file__).resolve().parents[2]
_VIPER_SRC = Path(viper.__file__).resolve().parents[1]

_STAGE = """
from bami.data.qc import select_cells, CellQcConfig
from bami.diagnostics.cell_retention import cell_retention
from viper import execution
from viper.authoring import input, plan, stage
from viper.outputs import output
from viper.roles import DataRole

if __name__ == "__main__":
    task = stage(
        select_cells, stage_id="select_cells",
        config=CellQcConfig(chunk_size=2),
        inputs=(input("atlas", path="atlas.h5ad", data_role=DataRole.TRAIN),),
        outputs={"cell_qc": output(relative_path="cell_qc.json", data_role=DataRole.TRAIN)},
        computations=(cell_retention,),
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


def _workspace(tmp_path: Path) -> None:
    """Copy the reviewed study sources into an isolated local store."""
    for name in (
        "src/bami/data/qc.py",
        "src/bami/data/normalize.py",
        "lean/Bami/Metrics/Normalize.lean",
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


def test_qc_stage(tmp_path: Path) -> None:
    """Reopen QC in a fresh process through its retention citation."""
    _workspace(tmp_path)
    with h5py.File(tmp_path / "atlas.h5ad", "w") as atlas:
        atlas["X"] = [[10], [10], [500], [500]]
        atlas["obs/_index"] = [b"a", b"b", b"c", b"d"]
        atlas["obs/gene"] = [b"non-targeting"] * 3 + [b"perturbed"]
        atlas["var/_index"] = [b"gene"]
    _run(tmp_path, _STAGE, _READER)


def _run(tmp_path: Path, stage: str, reader: str) -> None:
    """Commit the fixture and run measurement and publication independently."""
    (tmp_path / "measure.py").write_text(stage)
    (tmp_path / "reader.py").write_text(reader)
    for args in (
        ("init", "-q"),
        ("config", "user.name", "BAMI Test"),
        ("config", "user.email", "bami@example.com"),
        ("remote", "add", "origin", "https://github.com/example/bami-stage"),
        ("add", "."),
        ("commit", "-qm", "Run declared study computation"),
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

_NORMALIZE = """
from bami.data.normalize import NormalizeConfig, normalize_atlas, scaling_error
from viper import execution
from viper.authoring import input, plan, stage
from viper.outputs import output
from viper.roles import DataRole

if __name__ == "__main__":
    task = stage(
        normalize_atlas, stage_id="normalize_atlas",
        config=NormalizeConfig(target_sum=100, chunk_size=1),
        inputs=(
            input("atlas", path="atlas.h5ad", data_role=DataRole.TRAIN),
            input("cell_qc", path="qc.json", data_role=DataRole.TRAIN),
        ),
        outputs={"slim_atlas": output(relative_path="normalized.h5ad", data_role=DataRole.TRAIN)},
        computations=(scaling_error,),
    )
    run = execution.run(plan(stage=task, framework="numpy"))
    assert run.status == "succeeded", str(run.latest_attempt)[-2500:]
"""

_VERIFY_ERROR = r"""
from fractions import Fraction
from pathlib import Path
from shutil import which

from bami.data.normalize import scaling_error
from viper import metrics, publication
from viper.catalog import Catalog

item, = Catalog().measurements().items
result = publication.verify_result(
    computation=scaling_error, result=metrics.load(item.citation)
)
assert result.exact("value") == Fraction(1, 262144)
if which("latexmk") and which("pdflatex"):
    paper = publication.Paper("paper/main.tex")
    paper.bind("ScalingError", computation=scaling_error, result=item.citation)
    assert paper.build() == paper.verify()
    assert r"\frac{1}{262144}" in Path("paper/metrics.tex").read_text()
"""


def test_normalization_stage(tmp_path: Path) -> None:
    """The largest pre-log error occurs in the first chunk and survives replay."""
    _workspace(tmp_path)
    ad.AnnData(X=np.array([[1, 2], [1, 3]], dtype=np.float32)).write_h5ad(
        tmp_path / "atlas.h5ad"
    )
    (tmp_path / "qc.json").write_text(
        '{"source_cell_count":2,"qc_cell_count":2,"qc_cell_indices":[0,1],'
        '"qc_cell_ids":["0","1"]}'
    )
    (tmp_path / "paper").mkdir()
    (tmp_path / "paper/main.tex").write_text(
        r"\documentclass{article}\input{metrics.tex}"
        r"\begin{document}\ScalingError\end{document}"
    )
    _run(tmp_path, _NORMALIZE, _VERIFY_ERROR)
