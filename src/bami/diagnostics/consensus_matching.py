"""Check GPU-proposed matches between independently clustered restart halves."""

from hashlib import sha256
from math import sumprod
from struct import unpack

import torch
from scipy.optimize import linear_sum_assignment

from bami.diagnostics.portable_reference import units
from bami.diagnostics.restart_similarity import SCALE, cosine

PAIRS = ((7, 21), (13, 15), (19, 20))
ANCHORS = tuple(i for pair in PAIRS for i in pair)


def integer_rows(matrix):
    """Decode each binary32 vector as integers in common units of 2**-149."""
    for row in matrix:
        x = tuple(map(units, unpack(f"<{len(row)}I", row.tobytes())))
        norm = sumprod(x, x)
        if norm == 0:
            raise ValueError("Undefined cosine for zero center")
        yield x, norm


def enclosure_matrix(left, right):
    """Bound every true cosine with the existing integer square-root calculation."""
    return [[cosine(sumprod(x, y), a * b) for y, b in right] for x, a in left]


def verify_assignment(bounds, pairs):
    """Verify a rectangular assignment via feasible dual prices.

    Use lower endpoints for selected edges and upper endpoints for alternatives.
    A competing assignment has its greatest possible advantage at these values.
    For each matched i->k require price[j] >= price[k] + w[i,j] - w[i,k].
    Nonnegative prices with unused columns priced at zero certify optimality.
    """
    n, m = len(bounds), len(bounds[0])
    if n > m:
        verify_assignment(list(zip(*bounds, strict=True)), [(j, i) for i, j in pairs])
        return
    if (
        len(pairs) != n
        or {i for i, _ in pairs} != set(range(n))
        or len({j for _, j in pairs}) != n
        or any(j < 0 or j >= m for _, j in pairs)
    ):
        raise ValueError("Invalid one-to-one assignment")
    chosen = dict(pairs)
    weights = [
        [
            int((v.lower if chosen[i] == j else v.upper) * SCALE)
            for j, v in enumerate(row)
        ]
        for i, row in enumerate(bounds)
    ]
    prices = [0] * m
    for _ in range(m):
        before = prices.copy()
        for i, k in pairs:
            offset = prices[k] - weights[i][k]
            for j, w in enumerate(weights[i]):
                prices[j] = max(prices[j], offset + w)
        if before == prices:
            break
    dual = sum(prices) + sum(
        max(w - p for w, p in zip(row, prices, strict=True)) for row in weights
    )
    if dual != sum(weights[i][k] for i, k in pairs):
        raise ValueError("Assignment optimality unresolved")


def best(row):
    """Require an unambiguous nearest neighbor under all allowed cosine values."""
    k = max(range(len(row)), key=lambda i: row[i].lower)
    if any(v.upper >= row[k].lower for j, v in enumerate(row) if j != k):
        raise ArithmeticError("Ambiguous nearest neighbor")
    return k


def diagnostics(bounds, matches):
    """Calculate the two score means, mutual matches and directional margins."""
    verify_assignment(bounds, matches)
    n, m = len(bounds), len(bounds[0])
    if min(n, m) < 2:
        raise ValueError("A second candidate is required for the margin")
    low = sum(bounds[i][j].lower for i, j in matches)
    high = sum(bounds[i][j].upper for i, j in matches)

    def rounded(count):
        """Require both endpoints to round to the same binary64 result."""
        if float(low / count) != float(high / count):
            raise ArithmeticError("Ambiguous mean score")
        return float(low / count)

    rows = [best(row) for row in bounds]
    cols = [best(col) for col in zip(*bounds, strict=True)]
    scores = [[float(v.lower) for v in row] for row in bounds]
    if any(float(v.lower) != float(v.upper) for row in bounds for v in row):
        raise ArithmeticError("Ambiguous matrix score")
    margins = []
    for row in scores + list(zip(*scores, strict=True)):
        first, second = sorted(row, reverse=True)[:2]
        margins.append(first - second)
    return {
        "recovery": rounded(max(n, m)),
        "matched_cosine": rounded(min(n, m)),
        "mutual": sum(rows[i] == j and cols[j] == i for i, j in matches),
        "unmatched": abs(n - m),
        "margins": margins,
        "cosine": scores,
    }


def classify(left, right, matches):
    """Describe two reference programs only after fixing the cross-half match."""
    if len(set(left)) < 2 or len(set(right)) < 2:
        return "same_neighbor"
    if all(pair in matches for pair in zip(left, right, strict=True)):
        return "aligned"
    if all(pair in matches for pair in zip(left, reversed(right), strict=True)):
        return "swapped"
    return "other"


def identify(anchors, centers):
    """Find nearest half-centers for the six original programs of interest."""
    return [best(row) for row in enclosure_matrix(anchors, centers)]


def describe(fit, group):
    """Keep source indices, local labels and center identity for reconstruction."""
    return {
        "restarts": group,
        "labels": fit.cluster_assignments.tolist(),
        "retained": fit.retained_cluster_ids.tolist(),
        "centers_sha256": sha256(fit.programs.tobytes()).hexdigest(),
    }


def compare(a, b, left, right, anchors, device):
    """Propose the maximum cosine assignment and verify it independently."""
    x, y = [
        torch.as_tensor(fit.programs, dtype=torch.float64, device=device)
        for fit in (a, b)
    ]
    x = x / torch.linalg.vector_norm(x, dim=1, keepdim=True)
    y = y / torch.linalg.vector_norm(y, dim=1, keepdim=True)
    proposal = (x @ y.T).cpu().numpy()
    rows, cols = linear_sum_assignment(proposal, maximize=True)
    matches = list(zip(rows.tolist(), cols.tolist(), strict=True))
    u, v = list(integer_rows(a.programs)), list(integer_rows(b.programs))
    checked = diagnostics(enclosure_matrix(u, v), matches)
    # The reference programs enter only here. They never choose a match.
    la, lb = identify(anchors, u), identify(anchors, v)
    return dict(
        left=describe(a, left),
        right=describe(b, right),
        matches=matches,
        reference_left=la,
        reference_right=lb,
        **checked,
    )
