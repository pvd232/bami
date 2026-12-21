"""Check driver exit behavior independently of CUDA and atlas availability."""

import runpy
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.mark.parametrize("state", ["pending", "complete", "failed", "escaped"])
def test_shared_publication(monkeypatch, tmp_path, capsys, state):
    """Require four verified runs in one operation and one immediate status read."""
    study = SimpleNamespace(variants=("nb10_full", "linear_double", "poisson_clip"))
    stages = SimpleNamespace(
        preparation=Mock(), control_programs=Mock(return_value=study)
    )
    monkeypatch.setitem(sys.modules, "bami.pipeline", stages)
    path = tmp_path / "operation.json"
    driver = Path(__file__).resolve().parents[1] / "scripts/run_pipeline.py"
    main = runpy.run_path(str(driver))["main"]
    env = main.__globals__
    results = [
        SimpleNamespace(
            path=tmp_path / str(i),
            run_id=str(i),
            reference=object(),
            status="succeeded",
            publication_path=path,
        )
        for i in range(4)
    ]
    if state == "escaped":
        results[-1].publication_path = tmp_path / "other.json"
    settings = SimpleNamespace(destination=SimpleNamespace(kind="viper_cloud"))
    env["load_storage_settings"] = lambda: settings
    env["workflow"] = lambda: nullcontext(SimpleNamespace(operation_path=path))
    env["plan"] = Mock()
    env["execution"] = SimpleNamespace(run=Mock(side_effect=results))
    env["torch"] = SimpleNamespace(cuda=SimpleNamespace(get_device_name=lambda _: "L4"))
    status = SimpleNamespace(status=state, operation_path=path, error="upload failed")
    observe = env["publication_status"] = Mock(return_value=status)
    if state == "escaped":
        with pytest.raises(RuntimeError, match="escaped"):
            main()
        observe.assert_not_called()
        return
    if state == "failed":
        with pytest.raises(RuntimeError, match="upload failed"):
            main()
    else:
        main()
        output = capsys.readouterr().out
        assert output.count("Verified ") == 4
        assert f"Publication {state} {path}" in output
    observe.assert_called_once_with(path)
    stages.control_programs.assert_called_once_with(results[0].reference)
