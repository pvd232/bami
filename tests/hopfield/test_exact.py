"""Adversarial replay cases for the independent Lean acceptance gate."""

import subprocess
from fractions import Fraction

import numpy as np
import pytest

from bami.hopfield.exact import BIN, replay, solver


def test_wrong_support_zero_row_and_parallel_order():
    d = np.array([[3, 0], [0, 2], [0, 0]], "f4")
    x = np.array([[1, 1, 0], [0, 0, 1], [3, 4, 1]], "f4")
    expected = np.array([[1 / 3, 0.5], [0, 0], [1, 2]])
    for workers in (1, 2, 4, 8):
        with solver(d, workers) as solve:
            h, cert, stats = solve(x, np.zeros_like(expected))
            np.testing.assert_array_equal(h.view("u8"), expected.view("u8"))
            assert stats["repairs"] == 4
            other, _, _ = solve(x[::-1], expected[::-1])
            np.testing.assert_array_equal(other, expected[::-1])
            with pytest.raises(ValueError, match="Lean rejected"):
                replay(d, x, cert[::-1], h)


def test_raw_subnormal_and_mixed_exponents():
    tiny = np.nextafter(np.float32(0), np.float32(1))
    d = np.array([[tiny, 0], [0, 3]], "f4")
    x = np.array([[1, tiny], [tiny, 2]], "f4")
    with solver(d, 1) as solve:
        h, _, _ = solve(x, np.ones((2, 2)))
    np.testing.assert_array_equal(
        h, [[2.0**149, float(Fraction(1, 3 * 2**149))], [1.0, 2 / 3]]
    )


@pytest.mark.parametrize(
    "cert,word",
    [
        (b"1 0", 0.0),
        (b"1 2", 2.0),
        (b"0 1", 1.0),
        (b"1 -1", -1.0),
        (b"1 1", np.nextafter(1.0, 2.0)),
        (b"1 1", np.inf),
    ],
)
def test_reject_corrupted_witness(cert, word):
    d = np.ones((1, 1), "f4")
    with pytest.raises(ValueError, match="Lean rejected"):
        replay(d, d, [cert], np.array([[word]]))


def test_exact_midpoint_rounds_to_even():
    # h = (1 + 2^-53) from two equal columns of observations.
    d = np.ones((2, 1), "f4")
    x = np.array([[2, 2.0**-52]], "f4")
    with solver(d, 1) as solve:
        h, cert, _ = solve(x, np.ones((1, 1)))
    assert h.item() == 1.0
    with pytest.raises(ValueError, match="Lean rejected"):
        replay(d, x, cert, np.nextafter(h, np.inf))


def test_reject_bad_inputs_rank_truncation_and_trailing_rows():
    for bad in (-1.0, np.inf, np.nan):
        with pytest.raises(ValueError), solver(np.array([[bad]], "f4"), 1):
            pytest.fail()
    with (
        pytest.raises((ValueError, BrokenPipeError)),
        solver(np.ones((2, 2), "f4"), 1) as solve,
    ):
        solve(np.ones((1, 2), "f4"), np.ones((1, 2)))
    header = b"1 1 1\n1065353216\n1065353216\n"
    for tail in (b"", b"1 1 4607182418800017408\n1\n"):
        assert (
            subprocess.run(
                [BIN / "check_nnls"],
                input=header + tail,
                capture_output=True,
                check=False,
            ).returncode
            != 0
        )
