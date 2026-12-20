"""Check concurrent Lean replay preserves mode-specific results and receipts."""

from threading import Barrier

import numpy as np
import pytest
from numpy.typing import NDArray

from bami.diagnostics import cnmf_bank_scores as scores
from bami.diagnostics.restart_similarity import Interval


def test_signed_replays_are_independent_and_ordered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    barrier = Barrier(2, timeout=5)
    programs = np.zeros((12, 30, 4), dtype=np.float32)
    density: list[Interval] = []
    labels: list[NDArray[np.int32]] = []

    def fake_replay(
        actual: NDArray[np.float32],
        bounds: list[Interval],
        assignments: list[NDArray[np.int32]],
        *,
        signed: bool = False,
    ) -> scores.ReplayResult:
        assert actual is programs and bounds is density and assignments is labels
        barrier.wait()
        return [], {"mode": "projected" if signed else "native"}

    monkeypatch.setattr(scores, "replay", fake_replay)
    native, projected = scores.replay_modes(programs, density, labels, signed=True)
    assert native == ([], {"mode": "native"})
    assert projected == ([], {"mode": "projected"})


def test_nonnegative_replay_runs_once(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[bool] = []

    def fake_replay(
        programs: NDArray[np.float32],
        density: list[Interval],
        labels: list[NDArray[np.int32]],
        *,
        signed: bool = False,
    ) -> scores.ReplayResult:
        calls.append(signed)
        return [], {"mode": "native"}

    monkeypatch.setattr(scores, "replay", fake_replay)
    native, projected = scores.replay_modes(
        np.zeros((12, 30, 2), dtype=np.float32), [], [], signed=False
    )
    assert native == ([], {"mode": "native"})
    assert projected is None
    assert calls == [False]
