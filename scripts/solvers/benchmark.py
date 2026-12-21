"""Measure exact recovery and replay on the same development inputs.

    python scripts/solvers/benchmark.py development.npz --device cpu

Use the development digest and the candidates/consensus runs listed in
scripts/solvers/README.md. Build with verify.py first.
This standalone engineering benchmark leaves model selection unchanged.
"""

import json
import platform
from argparse import ArgumentParser
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np
from viper import artifact

from bami.solvers.exact import propose, solver


def pinned_run(run_id: str) -> str:
    """Resolve the exact cloud revision even in an empty local catalog."""
    pins = Path(__file__).with_name("bank_runs.json")
    uri = json.loads(pins.read_text())[run_id]
    if not uri.endswith(f"/{run_id}/resolved.yaml"):
        raise ValueError("incorrect VIPER run pin")
    return uri


@dataclass(frozen=True)
class Bank:
    """VIPER producer identities, expected bytes and retained program count."""

    fit: str
    consensus: str
    fit_digest: str
    consensus_digest: str
    programs: int


BANKS = {
    "nb10_full": Bank(
        "01MA8WGPKZFNMEQGMSZW52BZSD",
        "01MA8ZCWT502ENNBSBM60PB8KY",
        "befd3d595777dedd6003410a428ab08c572ec28fa58cfc48a20edaa9fc3cf3b5",
        "9b4f903b38ba5a7b80905a597e1bf1f0b8e2f5a655462db117aeb75c99876ab1",
        28,
    ),
    "linear_double": Bank(
        "01MA8W3G4P93G0T585KEDVDBB5",
        "01MA8WM4HZVYVMN5604FBFSWHW",
        "093930433c202fce384321a073615a5013d5a7e574a5005e19258331828abfed",
        "dde67e696f260f248ffb97840a271c1ddf328ac070ed86e2daff26b6c707a4c2",
        24,
    ),
    "poisson_clip": Bank(
        "01MA8PFAZXYN4Y50ZEPSQD6S36",
        "01MA8PG21AA8V6224TS3CCZWZE",
        "1c7cfd266a6bc3b5c65ef6d262cf5d8962898a5e4ae611b3c2c1e344dfe0ed08",
        "15146ca6de9b811b6139b43903ec656aeecce39321ddb4d447529ef215c1c94c",
        27,
    ),
}


def bank(name, candidate, consensus, genes):
    """Check both feature axes and the two pinned bank digests."""
    pin = BANKS[name]
    if (
        sha256(candidate).hexdigest() != pin.fit_digest
        or sha256(consensus).hexdigest() != pin.consensus_digest
    ):
        raise ValueError("unexpected bank digest")
    with np.load(BytesIO(candidate)) as fit, np.load(BytesIO(consensus)) as saved:
        if (
            fit["treatment"].item() != name
            or saved["candidate_sha256"].item() != pin.fit_digest
        ):
            raise ValueError("bank training lineage mismatch")
        for archive in (fit, saved):
            np.testing.assert_array_equal(archive["gene_ids"], genes)
            if name != "poisson_clip":
                axis = np.concatenate(
                    [
                        np.char.add(prefix, genes)
                        for prefix in ("positive:", "negative:")
                    ]
                )
                np.testing.assert_array_equal(archive["feature_ids"], axis)
        indices = np.flatnonzero(saved["primary_counts"] >= 9)
        decoder = saved["primary_centers"][indices].T.copy()
        if decoder.shape != (
            len(genes) * (1 if name == "poisson_clip" else 2),
            pin.programs,
        ):
            raise ValueError("unexpected retained bank dimensions")
        params = {
            key: fit[key]
            for key in ("training_sd", "intercept", "rates", "poisson_rates")
            if key in fit
        }
        return decoder, indices, params


def transform(name, counts, library, params):
    """Apply frozen exposure offsets to raw counts, using the training parameters."""
    exposure = library.astype(float)[:, None]
    if name == "linear_double":
        r = (
            counts
            * (10000 / exposure).astype("f4")
            / params["training_sd"].astype("f4")
            - params["intercept"]
        )
    elif name == "nb10_full":
        mu = exposure * params["rates"]
        r = (counts - mu) / np.sqrt(mu + mu**2 / 10)
    elif name == "poisson_clip":
        mu = exposure * params["poisson_rates"]
        return np.maximum((counts - mu) / np.sqrt(mu), 0).astype("f4")
    else:
        raise ValueError(name)
    r = r.astype("f4")
    return np.concatenate(
        [np.maximum(r, 0), np.maximum(-r, 0) * (2 if name == "linear_double" else 1)],
        axis=1,
    )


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
            d, _, params = bank(name, candidate, consensus, dev["gene_ids"])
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
