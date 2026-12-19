"""Exercise proof compilation, observed execution and publication independently."""

from dataclasses import replace
from fractions import Fraction
from itertools import product
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
import pytest
from viper import metrics, publication
from viper.metrics import metric

from bami.diagnostics.cell_retention import cell_retention
from bami.proofs import CellRetention


@metric(specification=CellRetention.rates)
def wrong(is_control, passes_qc):
    if is_control.size == 0:
        return None
    return {"retention": passes_qc.mean(), "exclusion": (~passes_qc).mean()}


@metric(specification=CellRetention.rates)
def equivalent(is_control, passes_qc):
    if is_control.size == 0:
        return None
    rejected = is_control & ~passes_qc
    return {"retention": (~rejected).mean(), "exclusion": rejected.mean()}


@metric(specification=CellRetention.rates)
def unsupported(is_control, passes_qc):
    if is_control.size == 0:
        return None
    return {"retention": is_control.sum(), "exclusion": passes_qc.mean()}


@metric(specification=CellRetention.rates)
def unguarded(is_control, passes_qc):
    return {"retention": passes_qc.mean(), "exclusion": (~passes_qc).mean()}


@pytest.fixture(autouse=True)
def workspace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("viper.toml").write_text("[workspace]\nschema_version = 2\n")


def test_complete_boolean_domain():
    plan = metrics.compile(cell_retention)
    for control, passed in product((False, True), repeat=2):
        result = plan.evaluate(np.array([control]), np.array([passed]))
        expected = int((not control) or passed)
        assert result.status == "certified"
        assert result.exact("retention") == expected
        assert result.exact("exclusion") == 1 - expected


def test_replay_and_display(published):
    a = np.array([True, True, False])
    b = np.array([True, False, False])
    plan = metrics.compile(cell_retention, a, b)
    a[:] = False
    result = metrics.evaluate(plan)
    assert metrics.load(result.ref).fields == result.fields
    assert result.exact("retention") == Fraction(2, 3)
    assert result.exact("exclusion") == Fraction(1, 3)
    with pytest.raises(ValueError, match="verified stage measurement"):
        publication.figure(computation=cell_retention, result=result)
    result = published["cell_retention"]
    ref = result.ref
    svg = publication.figure(computation=cell_retention, result=result)
    assert ElementTree.fromstring(svg).attrib["data-result"] == ref.digest
    assert ">2/3<" in svg and ">1/3<" in svg
    assert "2/3" in publication.table(computation=cell_retention, result=result)
    assert "matches_rates" in publication.method(
        computation=cell_retention, result=result
    )
    with pytest.raises(ValueError, match="wrong metric"):
        publication.figure(computation=equivalent, result=result)
    with pytest.raises(ValueError):
        publication.figure(
            computation=cell_retention, result=result.model_copy(update={"fields": ()})
        )
    with pytest.raises(TypeError):
        publication.figure(computation=cell_retention, result={"retention": 1.0})
    with pytest.raises(TypeError):
        publication.figure(computation=cell_retention, result=result, values=[1, 0])


def test_static_check():
    assert metrics.compile(equivalent).eligible
    with pytest.raises(
        ValueError, match="is_control=False, passes_qc=False gives 0, expected 1"
    ):
        metrics.compile(wrong)
    with pytest.raises(ValueError, match="Boolean mean"):
        metrics.compile(unsupported)
    with pytest.raises(ValueError, match="empty population"):
        metrics.compile(unguarded)


def test_invalid_calls():
    plan = metrics.compile(cell_retention)
    empty = np.array([], dtype=bool)
    assert plan.evaluate(empty, empty) is None
    with pytest.raises(ValueError, match="same length"):
        plan.evaluate(empty, np.array([True]))
    for bad in (np.array([1]), np.array([[True]]), [True]):
        with pytest.raises(ValueError, match="Boolean array"):
            plan.evaluate(bad, bad)
    with pytest.raises(TypeError):
        metrics.evaluate(metrics.compile(cell_retention, empty, empty), empty, empty)
    with pytest.raises(ValueError, match="stale"):
        replace(plan, identity="0" * 64).evaluate(empty, empty)


def test_changed_specification(monkeypatch):
    declaration = cell_retention.__viper_metric__
    stale = replace(declaration.specification, sha256="a" * 64)
    monkeypatch.setattr(
        cell_retention, "__viper_metric__", replace(declaration, specification=stale)
    )
    with pytest.raises(ValueError, match="Lean source changed"):
        metrics.compile(cell_retention)
