"""Check the public compiler against independent exact restart calculations."""

import os
from pathlib import Path

import pytest

from bami.diagnostics import compiled_restart as compiled
from bami.diagnostics import portable_reference as oracle


@pytest.fixture(scope="module")
def inputs() -> Path:
    """Use the same pinned four files as the independent reference suite."""
    return Path(os.environ["BAMI_PORTABLE_INPUTS"])


@pytest.mark.parametrize("key", [(13, 15, 5, 6), oracle.SENTINEL])
def test_compiled_restart(
    inputs: Path, key: oracle.Key, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Require each exact fraction, encoded value and classification in order."""
    src = oracle.source(inputs)
    groups = dict(src.entries)[key]
    expected = oracle.Arithmetic(src).record(key, groups)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "viper.toml").touch()
    result = compiled.measure_restart(inputs, key)
    assert result.status == "certified"
    assert tuple(result.exact(name) for name in oracle.FIELDS) == expected.exact
    assert result.fields == tuple(zip(oracle.FIELDS, expected.words, strict=True))
    assert tuple(result[k] for k in oracle.FIELDS) == tuple(map(float, expected.exact))
    gap = result.exact("same_minus_swapped")
    assert int(gap > 0) - int(gap < 0) == expected.sign
    if key == oracle.SENTINEL:
        assert result.fields[-1][1] == 0x3FB705674BE9F9FF
        assert expected.shortcut == 0x3FB705674BE9FA00
    else:
        assert tuple(map(len, groups)) == (2, 2, 1, 1)
        assert gap < 0


def test_invalid_key(inputs: Path) -> None:
    """Reject reversed restart order and integer lookalikes."""
    with pytest.raises(KeyError):
        compiled.measure_restart(inputs, (13, 15, 7, 5))
    with pytest.raises(ValueError, match="integer"):
        compiled.measure_restart(inputs, (13, 15, True, 7))


def test_reject_native(inputs: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject a native plan before either execution path runs."""
    from types import SimpleNamespace

    def decline(*args: object, **kwargs: object) -> SimpleNamespace:
        return SimpleNamespace(eligible=False, reason="unsupported_operation")

    def unexpected(plan: object) -> None:
        pytest.fail("executed a declined plan")

    monkeypatch.setattr(compiled.metrics, "compile", decline)
    monkeypatch.setattr(compiled.metrics, "evaluate", unexpected)
    with pytest.raises(ValueError, match="uncertified"):
        compiled.measure_restart(inputs, oracle.SENTINEL)
