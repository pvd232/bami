"""Prepare a fresh, self-contained synthetic stage workspace."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import viper

_ROOT = Path(__file__).resolve().parents[3]
_VIPER_SRC = Path(viper.__file__).resolve().parents[1]


def record(tmp_path: Path, reader: str = "") -> None:
    """Record the input and exact stage sources before executing the worker."""
    if any(tmp_path.iterdir()):
        raise FileExistsError("choose an empty workspace")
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
    shutil.copyfile(_ROOT / "scripts/retention_stage.py", tmp_path / "measure.py")
    if reader:
        (tmp_path / "reader.py").write_text(reader)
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

    subprocess.run(
        [sys.executable, "measure.py"],
        cwd=tmp_path,
        check=True,
        env={**os.environ, "PYTHONPATH": source},
    )
