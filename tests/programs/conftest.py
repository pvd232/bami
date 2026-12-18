"""Reuse a sealed synthetic run, keeping each verification workspace isolated."""

import shutil
from pathlib import Path

import pytest
from viper import metrics
from viper.catalog import Catalog

from bami.diagnostics.synthetic import record


@pytest.fixture(scope="session")
def recorded_run(tmp_path_factory):
    root = tmp_path_factory.mktemp("recorded-retention")
    record(root)
    return root


@pytest.fixture
def published(recorded_run: Path, tmp_path: Path, monkeypatch):
    root = shutil.copytree(recorded_run, tmp_path / "recorded")
    monkeypatch.chdir(root)
    rows = Catalog().measurements().items
    assert len(rows) == 2
    return {row.metric_id: metrics.load(row.citation) for row in rows}
