"""Exercise document transfer through a closed, relocated VIPER workspace."""

import json
import runpy
import shutil
from pathlib import Path

import pytest
from viper import metrics
from viper.evidence import VerificationError


def test_document_workspace_transfer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    script = Path(__file__).resolve().parents[2] / "scripts/replay_metric_documents.py"
    cli = runpy.run_path(str(script))
    source = tmp_path / "writer"
    reader = tmp_path / "reader"
    cli["create"](source)
    assert {
        p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file()
    } == {
        ".viper/store/registry.sqlite3",
        "viper.toml",
        "results.json",
        "retention.html",
        "rate.html",
    }
    shutil.copytree(source, reader)
    shutil.rmtree(source)

    def fail_remeasurement(*args: object, **kwargs: object) -> None:
        pytest.fail("the receiving workspace must reload the saved occurrences")

    monkeypatch.setattr(metrics, "evaluate", fail_remeasurement)
    cli["verify"](reader)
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
