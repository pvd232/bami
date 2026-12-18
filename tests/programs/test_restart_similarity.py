"""Exercise the cosine arithmetic and the boundary between replay and TeX."""

import struct
from fractions import Fraction

import pytest

from bami.diagnostics.restart_similarity import Interval, cosine, group_similarity
from scripts.verify_restart_similarity import number, validate_panel


def test_candidate_pairs_receive_equal_weight():
    # Mean cosine is 1/2. Cosine of the mean would give 1/sqrt(5).
    rows = [
        struct.pack("<2f", *xy) + bytes(1998 * 4) for xy in [(1, 0), (0, 2), (3, 0)]
    ]
    group = group_similarity(rows)
    assert group((0, 1), (2,)) == Interval(Fraction(1, 2), Fraction(1, 2))


def test_scale_and_sign():
    score = cosine(1, 2)
    assert score == cosine(6, 72)
    assert score.lower**2 < Fraction(1, 2) < score.upper**2
    assert cosine(-1, 2) == Interval(-score.upper, -score.lower)
    assert cosine(0, 1).sign() == 0


def test_zero_norm_and_ambiguous_intervals():
    with pytest.raises(ValueError):
        cosine(0, 0)
    uncertain = Interval(Fraction(-1), Fraction(1))
    with pytest.raises(ArithmeticError):
        uncertain.sign()
    with pytest.raises(ArithmeticError):
        uncertain.word()
    with pytest.raises(ArithmeticError):
        number({"lower": "1/3", "upper": "1/2"})


@pytest.mark.parametrize("changed", [False, 0.0, 1])
def test_replay_rejects_a_different_type_or_word(changed):
    with pytest.raises(ValueError, match="Lean replay"):
        validate_panel({"bits": changed}, {"bits": 0})
