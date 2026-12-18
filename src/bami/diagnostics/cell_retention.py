"""Measure the actual cell retention policy from two aligned Boolean columns."""

from numpy import bool_, float64
from numpy.typing import NDArray
from viper.metrics import metric

from bami.proofs import CellRetention


@metric(specification=CellRetention.rates)
def cell_retention(
    is_control: NDArray[bool_], passes_qc: NDArray[bool_]
) -> dict[str, float64] | None:
    """Keep all perturbed cells and the controls that pass QC."""
    if is_control.size == 0:
        return None
    retained = (~is_control) | passes_qc
    return {
        "retention": retained.mean(),
        "exclusion": (~retained).mean(),
    }
