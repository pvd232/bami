"""Measure one saved restart comparison through VIPER's public compiler."""

from io import BytesIO
from pathlib import Path

import numpy as np
from numpy.typing import ArrayLike, NDArray
from viper import portable
from viper.artifact_values import FileObject
from viper.references import FileIdentity

from .portable_selection import Key, recover_panel
from .restart_scores import FIELDS


def restart_metric(
    a_r: NDArray[np.float32],
    b_r: NDArray[np.float32],
    a_s: NDArray[np.float32],
    b_s: NDArray[np.float32],
) -> dict[str, ArrayLike]:
    """Compare the original assignment and the swap in one expression."""
    # Rows are members of one group. Columns follow the saved gene order.
    a, b = a_r.mean(axis=0), b_r.mean(axis=0)
    c, d = a_s.mean(axis=0), b_s.mean(axis=0)
    ac, bd, ad, bc = a @ c, b @ d, a @ d, b @ c

    # Keep the gap inside the expression so each output rounds only once.
    same, swapped = (ac + bd) / 2, (ad + bc) / 2
    return {
        "a_r_a_s": ac,
        "b_r_b_s": bd,
        "a_r_b_s": ad,
        "b_r_a_s": bc,
        "same": same,
        "swapped": swapped,
        "same_minus_swapped": same - swapped,
    }


def measure_restart(inputs: Path, key: Key) -> portable.Result:
    """Resolve a pinned comparison and require all seven certified fields."""
    if any(type(i) is not int for i in key):
        raise ValueError("expected integer program and restart identifiers")
    panel = recover_panel(inputs)
    rows = dict(panel.entries)[key]
    raw = b"".join(panel.bits)
    source = FileObject(FileIdentity.from_bytes(raw), lambda: BytesIO(raw))
    table = np.frombuffer(raw, dtype="<f4").reshape(-1, len(panel.genes))

    # Retain the original flat row numbers, including singleton groups.
    groups = {
        role: portable.Group(source, panel.genes, ids, table[list(ids)])
        for role, ids in zip(("a_r", "b_r", "a_s", "b_s"), rows, strict=True)
    }
    plan = portable.compile(restart_metric, **groups)
    if plan.route != "portable":
        raise ValueError(f"uncertified restart plan for {key}: {plan.reason}")

    result = portable.evaluate(plan)
    if result.status != "certified" or tuple(k for k, _ in result.fields) != FIELDS:
        raise ValueError(f"invalid restart result for {key}")
    return result
