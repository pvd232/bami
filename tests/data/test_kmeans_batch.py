"""Exercise the production binary protocol and exact Lloyd decision in Lean."""

import subprocess
from dataclasses import replace
from pathlib import Path

import pytest
import torch

from bami.diagnostics.exact_kmeans import (
    ExactKMeansResult,
    _batch_packet,
    certify_kmeans,
    certify_kmeans_batch,
)

CHECKER = Path(__file__).resolve().parents[2] / "lean/.lake/build/bin/exactKMeans"
pytestmark = pytest.mark.skipif(not CHECKER.is_file(), reason="Build exactKMeans first")


def witnesses():
    # Both are fixed points. For the second solution the observation at 2
    # lies exactly halfway between centers and must use cluster zero.
    x = torch.tensor([[0.0], [1.0], [2.0], [5.0]], dtype=torch.float32)
    a = ExactKMeansResult(torch.tensor([0, 0, 0, 1]), x[[1, 3]], torch.tensor(0), 1)
    b = replace(a, labels=torch.tensor([1, 1, 0, 0]), centers=x.new_tensor([[3.5], [0.5]]))
    return x, a, b


def test_order_and_integer_units():
    x, a, b = witnesses()
    unit = 1 << 298
    assert certify_kmeans_batch(x, [b, a, b]) == (5 * unit, 2 * unit, 5 * unit)
    assert certify_kmeans(x, a) == 2 * unit


def test_reject_entire_batch_on_bad_centroid_or_tie():
    x, a, b = witnesses()
    shifted = torch.nextafter(a.centers, torch.zeros_like(a.centers))
    for invalid in [
        replace(a, centers=shifted),
        replace(b, labels=1 - b.labels, centers=b.centers.flip(0)),
        replace(a, labels=torch.zeros_like(a.labels)),
    ]:
        with pytest.raises(subprocess.CalledProcessError) as exc:
            certify_kmeans_batch(x, [b, invalid, a])
        assert exc.value.stdout == b""


def test_shape_length_and_label_guards():
    x, a, b = witnesses()
    with pytest.raises(ValueError):
        _batch_packet(x, [])
    with pytest.raises(ValueError):
        _batch_packet(x, [a, replace(b, labels=b.labels + 2**32)])
    valid = _batch_packet(x, [a, b])
    for packet in (valid[1:], valid[:-1], valid + b"\x00", b"BAD!" + valid[4:]):
        reply = subprocess.run([str(CHECKER)], input=packet, capture_output=True)
        assert reply.returncode != 0 and reply.stdout == b""


def test_center_needs_more_bits_than_inputs():
    # This input is an odd multiple of 2^-58. Its midpoint with zero needs
    # one extra bit, so the checker must recover the original integer units.
    odd = (1 << 23) + 1
    x = torch.tensor([[0.0], [odd * 2**-58]], dtype=torch.float32)
    result = ExactKMeansResult(torch.tensor([0, 0]), x[1:] / 2, torch.tensor(0), 1)
    assert certify_kmeans(x, result) == 2 * (odd << 90) ** 2
