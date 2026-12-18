"""Compute true cosine diagnostics from the frozen restart fit inside VIPER."""

import csv
import json
import math
import struct
from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from hashlib import sha256
from io import BytesIO, StringIO
from itertools import combinations, product

import numpy as np
from viper.config import DiagnosticConfig
from viper.metrics import observation
from viper.stages import StageContext, diagnostic

from bami.diagnostics import portable_reference as reference
from bami.diagnostics.population_rate import population_rate
from bami.diagnostics.restart_coverage import coverage_from_fit
from bami.diagnostics.restart_panel import (
    ASSIGNMENTS,
    PAIRS,
    PINS,
    TENSOR,
    Group,
    enumerate_entries,
)

# Inclusive rational enclosures. Both endpoints must determine the same word.
SCALE = 1 << 128


@dataclass(frozen=True)
class Interval:
    """Enclose a score until final rounding, preserving signed differences."""

    lower: Fraction
    upper: Fraction

    def __sub__(self, other):
        """Use opposite endpoints when subtracting the swapped score."""
        return Interval(self.lower - other.upper, self.upper - other.lower)

    def word(self) -> int:
        """Reject any interval spanning more than one binary64 rounding cell."""
        word = reference.encode(self.lower)
        if word != reference.encode(self.upper):
            raise ArithmeticError("Unresolved binary64 rounding")
        return word

    def sign(self) -> int:
        """Count a tie only when both endpoints are exactly zero."""
        if self.lower > 0:
            return 1
        if self.upper < 0:
            return -1
        if self.lower == self.upper == 0:
            return 0
        raise ArithmeticError("Unresolved separation sign")

    def evidence(self) -> dict:
        """Keep the exact interval with the single rounded word."""
        return {"lower": str(self.lower), "upper": str(self.upper), "bits": self.word()}


def mean(scores) -> Interval:
    """Weight each element equally at the current level of aggregation."""
    values = tuple(scores)
    if not values:
        raise ValueError("Expected at least one comparison")
    return Interval(
        sum(x.lower for x in values) / len(values),
        sum(x.upper for x in values) / len(values),
    )


def cosine(dot: int, squared_norm_product: int) -> Interval:
    """Bound a signed cosine with integer square roots, including subnormals."""
    b = squared_norm_product
    if b <= 0 or dot * dot > b:
        raise ValueError("Invalid norms or inner product")
    a = (dot * SCALE) ** 2
    k = math.isqrt(a // b)
    lo = Fraction(k, SCALE)
    hi = Fraction(k + int(k * k * b != a), SCALE)
    return Interval(-hi, -lo) if dot < 0 else Interval(lo, hi)


def group_similarity(rows):
    """Prepare one fit-local cache of exact candidate pair calculations."""
    coords = [tuple(map(reference.units, struct.unpack("<2000I", row))) for row in rows]
    norm = [math.sumprod(x, x) for x in coords]
    if any(n == 0 for n in norm):
        raise ValueError("Zero candidate norm")

    @cache
    def pair(i: int, j: int) -> Interval:
        """The common binary32 scale cancels in numerator and denominator."""
        return cosine(math.sumprod(coords[i], coords[j]), norm[i] * norm[j])

    @cache
    def group(left: Group, right: Group) -> Interval:
        """Average each candidate pair before averaging across restarts."""
        return mean(pair(i, j) for i, j in product(left, right))

    return group


def panel_scores(payload: bytes, inventory: bytes) -> tuple[list, list]:
    """Read the original gene coordinates and reconstruct the two populations."""
    counts = coverage_from_fit(payload)
    if sha256(inventory).hexdigest() != PINS[PAIRS]:
        raise ValueError("Different comparison panel")
    pairs = tuple(
        (int(row["program_a"]), int(row["program_b"]))
        for row in csv.DictReader(StringIO(inventory.decode()))
    )
    with np.load(BytesIO(payload), allow_pickle=False) as fit:
        labels = tuple(map(int, fit[ASSIGNMENTS].flat))
        ids = tuple(map(int, fit["retained_cluster_ids"]))
        vectors = fit[TENSOR]
        if vectors.shape != (12, 30, 2000) or vectors.dtype.str != "<f4":
            raise ValueError("Unexpected candidate tensor")
        group = group_similarity(row.tobytes() for row in vectors.reshape(360, 2000))

    # One vote per represented restart pair within each retained program.
    programs = []
    for p, n in zip(ids, counts, strict=True):
        groups = [
            tuple(i for i in range(start, start + 30) if labels[i] == p)
            for start in range(0, 360, 30)
        ]
        present = [g for g in groups if g]
        if len(present) != n:
            raise ValueError("Inconsistent restart coverage")
        score = mean(group(a, b) for a, b in combinations(present, 2))
        programs.append((p, math.comb(n, 2), score))

    # For a swap, both programs must appear in both restarts.
    comparisons = []
    for key, (a, b, c, d) in enumerate_entries(labels, pairs, 30):
        ac, bd, ad, bc = group(a, c), group(b, d), group(a, d), group(b, c)
        same, swapped = mean((ac, bd)), mean((ad, bc))
        comparisons.append((key, (ac, bd, ad, bc, same, swapped, same - swapped)))
    if (len(programs), len(pairs), len(comparisons)) != (19, 51, 1978):
        raise ValueError("Different comparison inventory")
    return programs, comparisons


@observation
def restart_summary(consistencies: tuple, gaps: tuple) -> dict[str, float]:
    """Compute final means and classify comparisons before rounding."""
    signs = [gap.sign() for gap in gaps]
    return {
        "mean_consistency": float(reference.decoded(mean(consistencies).word())),
        "mean_separation": float(reference.decoded(mean(gaps).word())),
        "original_favored": float(signs.count(1)),
        "swap_favored": float(signs.count(-1)),
        "ties": float(signs.count(0)),
    }


@diagnostic(config=DiagnosticConfig)
def measure_similarity(context: StageContext[DiagnosticConfig]) -> None:
    """Record the two means, sign counts, exact count ratio and full evidence."""
    programs, comparisons = panel_scores(
        context.input_file("fit").read_bytes(),
        context.input_file("pairs").read_bytes(),
    )
    scores = tuple(score for _, _, score in programs)
    gaps = tuple(fields[-1] for _, fields in comparisons)
    summary = context.evaluate(restart_summary, scores, gaps)
    # VIPER certifies division of the supplied counts. Independent Lean replay
    # below the experiment boundary checks how the counts were obtained.
    rate = context.evaluate(
        population_rate,
        int(summary["original_favored"]),
        len(gaps),
        require_certified=True,
    )
    report = {
        "summary": summary.ref.digest,
        "rate": rate.ref.digest,
        "programs": [
            {"program": p, "restart_pairs": n, "consistency": value.evidence()}
            for p, n, value in programs
        ],
        "comparisons": [
            {
                "key": key,
                "sign": fields[-1].sign(),
                "fields": [v.evidence() for v in fields],
            }
            for key, fields in comparisons
        ],
        "mean_consistency": mean(scores).evidence(),
        "mean_separation": mean(gaps).evidence(),
        **{
            name: int(summary[name])
            for name in ("original_favored", "swap_favored", "ties")
        },
    }
    context.outputs["similarity"].write_text(json.dumps(report, separators=(",", ":")))
