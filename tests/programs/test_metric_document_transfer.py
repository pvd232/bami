"""Exercise document transfer through a closed, relocated VIPER workspace."""

import json
import runpy
import shutil
import sys
from pathlib import Path

import pytest
from viper import metrics
from viper.evidence import VerificationError


def test_document_workspace_transfer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, recorded_run: Path
) -> None:
    script = Path(__file__).resolve().parents[2] / "scripts/replay_metric_documents.py"
    cli = runpy.run_path(str(script))
    source = tmp_path / "writer"
    reader = tmp_path / "reader"
    shutil.copytree(recorded_run, source)

    def inventory() -> set[str]:
        return {
            p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file()
        }

    original = inventory()
    assert {
        ".viper/store/registry.sqlite3",
        "viper.toml",
        "measure.py",
        "cells.json",
    } <= original
    cli["render"](source)
    assert inventory() == original | {"results.json", "retention.html", "rate.html"}
    shutil.copytree(source, reader)
    shutil.rmtree(source)

    def fail_remeasurement(*args: object, **kwargs: object) -> None:
        pytest.fail("the receiving workspace must reload the saved occurrences")

    monkeypatch.setattr(metrics, "evaluate", fail_remeasurement)
    cli["verify"](reader)
    # A paper can use its own layout. Validate the generated data independently.
    export = script.with_name("paper_metrics.py")
    digest = json.loads((reader / "results.json").read_bytes())["retention"]
    with monkeypatch.context() as env:
        env.chdir(reader)
        argv = [str(export), "--result", digest]
        env.setattr(sys, "argv", argv)
        runpy.run_path(str(export), run_name="__main__")
        data = Path("paper/latex/metrics.tex")
        assert r"\newcommand{\CellRetentionRatio}{2/3}" in data.read_text()
        assert r"\newcommand{\CellRetentionPercent}{66.67}" in data.read_text()
        assert digest in data.read_text()
        env.setattr(sys, "argv", [*argv, "--check"])
        runpy.run_path(str(export), run_name="__main__")
        data.write_text(data.read_text().replace("66.67", "99.99"))
        with pytest.raises(SystemExit, match="differs from verified result"):
            runpy.run_path(str(export), run_name="__main__")
    rate = reader / "rate.html"
    original = rate.read_bytes()
    rate.write_bytes(original.replace(b"2/3", b"1/3"))
    with pytest.raises(VerificationError, match="document differs"):
        cli["verify"](reader)
    rate.write_bytes(original)
    index = reader / "results.json"
    refs = json.loads(index.read_bytes())
    refs["retention"] = refs["rate"]
    index.write_text(json.dumps(refs))
    with pytest.raises(VerificationError, match="wrong metric"):
        cli["verify"](reader)
