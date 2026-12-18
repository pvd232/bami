"""Measure one saved restart comparison through VIPER's public compiler."""

from pathlib import Path

import numpy as np
from numpy.typing import ArrayLike, NDArray
from viper import metrics
from viper.ontology import MetricResult

from .restart_panel import Key, Panel, recover_panel
from .restart_scores import FIELDS


@metrics.metric(metric_id="restart_separation")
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


def measure_restart(inputs: Path | Panel, key: Key) -> MetricResult:
    """Select the saved comparison and require every certified field."""
    fit = inputs if isinstance(inputs, Panel) else recover_panel(inputs)
    groups = fit.restart_groups(programs=key[:2], restarts=key[2:])
    plan = metrics.compile(restart_metric, **groups)
    if not plan.eligible or plan.fields != FIELDS:
        raise ValueError(f"uncertified restart plan for {key}: {plan.reason}")
    ref = metrics.evaluate(plan)
    result = metrics.load(ref)
    if result.status != "certified" or tuple(k for k, _ in result.fields) != FIELDS:
        raise ValueError(f"invalid restart result for {key}")
    return result
