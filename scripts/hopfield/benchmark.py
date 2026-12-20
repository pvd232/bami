"""Measure exact recovery and replay on the same development inputs.

    python scripts/hopfield/benchmark.py /tmp/cnmf03b-mass.lsSCOlcc/development.npz --device cpu

Use the development digest and the candidates/consensus runs listed in
experiments/exact_nnls_hopfield/JOURNAL.md. Build with verify.py first.
This standalone engineering benchmark leaves model selection unchanged.
"""

import json
import platform
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np
from viper import artifact

from bami.hopfield.exact import propose, solver
from bami.hopfield.project import BANKS, bank, pinned_run, transform


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("development", type=Path)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    args = parser.parse_args()
    # 1. Use exactly the same cells in the same feature order in all trials.
    payload = args.development.read_bytes()
    if (
        sha256(payload).hexdigest()
        != "9b3e35555b0ca93e46c9fdf65b71c75012197346d07f8730c469d277fa7473c7"
    ):
        raise ValueError("different development split")
    with np.load(BytesIO(payload)) as dev:
        for name, pin in BANKS.items():
            # 2. Resolve original bank bytes and exclude overlapping training cells.
            candidate = artifact(
                pinned_run(pin.fit), "candidates", stage=f"fit_{name}"
            ).read_bytes()
            consensus = artifact(
                pinned_run(pin.consensus), "consensus", stage="fit_shared_consensus"
            ).read_bytes()
            with np.load(BytesIO(candidate)) as fit:
                if np.intersect1d(dev["cell_ids"], fit["cell_ids"]).size:
                    raise ValueError("development overlaps training")
            start = perf_counter()
            d, _, params = bank(name, candidate, consensus, dev["gene_ids"], None)
            x = transform(name, dev["counts"], dev["library_sizes"], params)
            proposal = propose(d, args.device)
            ready = perf_counter()
            h = proposal(x)
            proposed = perf_counter()
            # 3. Separate setup, batched recovery and full independent replay.
            expected = None
            for workers in (1, 2, 4, 8):
                trials = []
                with solver(d, workers) as solve:
                    for _ in range(4):
                        checked, _, diag = solve(x, h)
                        if expected is None:
                            expected = checked.view("u8").copy()
                        np.testing.assert_array_equal(expected, checked.view("u8"))
                        trials.append(diag)
                print(
                    json.dumps(
                        {
                            "arm": name,
                            "workers": workers,
                            "rows": len(x),
                            "host": platform.platform(),
                            "device": args.device,
                            "setup_s": ready - start,
                            "proposal_s": proposed - ready,
                            "first": trials[0],
                            "median": {
                                k: median(t[k] for t in trials[1:]) for k in diag
                            },
                        }
                    ),
                    flush=True,
                )


if __name__ == "__main__":
    main()
