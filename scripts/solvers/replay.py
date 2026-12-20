"""Check all coordinates of a saved projection in Lean.

    python scripts/solvers/replay.py projection.h5

Use an archived projection with the HDF5 fields listed in README.md. Build check_nnls
with python scripts/solvers/verify.py in the same BAMI revision first.
"""

from argparse import ArgumentParser
from pathlib import Path

import h5py
import numpy as np

from bami.solvers.exact import replay


def check(path: Path) -> int:
    """Recheck stored input words, rational certificates and binary64 results."""
    # 1. Verify that each stored row has one distinct cell identifier.
    with h5py.File(path, "r") as data:
        decoder = data["decoder"][:]
        n = len(data["barcode"])
        if (
            not n
            or len(np.unique(data["barcode"][:])) != n
            or any(len(data[key]) != n for key in ("x", "witness", "h"))
        ):
            raise ValueError("invalid stored projection axes")
        # 2. Recompute KKT and rounding in batches without invoking the producer.
        for start in range(0, n, 1024):
            rows = slice(start, start + 1024)
            replay(decoder, data["x"][rows], data["witness"][rows], data["h"][rows])
    return n


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("projection", type=Path)
    print(f"Accepted {check(parser.parse_args().projection)} rows")
