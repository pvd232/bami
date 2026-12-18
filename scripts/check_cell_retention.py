"""Run the checked cell retention example on three synthetic cells.

From the BAMI source preview with VIPER on PYTHONPATH, run
    python scripts/check_cell_retention.py
"""

import os
from pathlib import Path
from tempfile import mkdtemp

import numpy as np
from numpy.typing import NDArray
from viper import metrics, publication
from viper.catalog import Catalog

from bami.diagnostics.cell_retention import cell_retention
from bami.diagnostics.population_rate import population_rate
from bami.diagnostics.synthetic import record
from bami.proofs import CellRetention


@metrics.metric(specification=CellRetention.rates)
def controls_only(
    is_control: NDArray[np.bool_], passes_qc: NDArray[np.bool_]
) -> dict[str, np.float64] | None:
    """Demonstrate an error that drops perturbed cells failing QC."""
    if is_control.size == 0:
        return None
    return {"retention": passes_qc.mean(), "exclusion": (~passes_qc).mean()}


def main() -> None:
    """Compile both rules and render the verified numerical result."""
    # 1. Check both functions before passing any sample values.
    metrics.compile_many(cell_retention, population_rate)
    try:
        metrics.compile(controls_only)
    except ValueError as exc:
        if "gives 0, expected 1" not in str(exc):
            raise
        print(f"Rejected incorrect rule — {exc}")
    else:
        raise AssertionError("expected rejection of the incorrect rule")

    # Read the two original claims after the synthetic stage succeeds.
    refs = {item.metric_id: item.citation for item in Catalog().measurements().items}
    result = metrics.load(refs["cell_retention"])

    # 3. Both renderers replay the same saved result before displaying values.
    print(publication.method(computation=cell_retention, result=result))
    report = publication.document(computation=cell_retention, result=result)
    Path("retention.html").write_bytes(report)
    publication.verify(
        Path("retention.html").read_bytes(), computation=cell_retention, result=result
    )
    print("Verified document written to", Path("retention.html").resolve())
    print(publication.table(computation=cell_retention, result=result))
    svg = publication.figure(computation=cell_retention, result=result)
    Path("retention.svg").write_text(svg)
    print("Verified SVG written to", Path("retention.svg").resolve())

    # 4. Verify the independent scalar program against its exact Lean definition.
    ratio = metrics.load(refs["population_rate"])
    if ratio.exact("value") != result.exact("retention"):
        raise AssertionError("independent scalar and row calculations differ")
    content = publication.document(computation=population_rate, result=ratio)
    publication.verify(content, computation=population_rate, result=ratio)
    Path("rate.html").write_bytes(content)
    print("Verified rational calculation and document", Path("rate.html").resolve())


if __name__ == "__main__":
    # Keep example artifacts separate from production measurements.
    root = Path(mkdtemp(prefix="cell-retention-"))
    record(root)
    os.chdir(root)
    main()
