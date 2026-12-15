"""Compare actual dot and norm dispatch with a common reduction on this saved fit."""

import hashlib
import itertools
import json
import os
from pathlib import Path
from statistics import median
from time import perf_counter_ns

import numpy as np

fit = (
    Path(os.environ["BAMI_SAVED_RUN"])
    / "stages/fit_control_programs/control_programs/control_programs.npz"
)
assert (
    hashlib.sha256(fit.read_bytes()).hexdigest()
    == "04a3cd33a7e4d409ed10d66f0ad3925ede0381767a97bf8a5aea0205673b5acf"
)
with np.load(fit) as bank:
    rows = bank["programs"].astype("<f8")
assert rows.shape == (19, 2000)
i, j = np.triu_indices(len(rows), 1)
indices = list(itertools.combinations(range(len(rows)), 2))


def record(values):
    v = np.asarray(values, dtype=">f8")
    return hashlib.sha256(v.tobytes()).hexdigest()


norms = [np.linalg.norm(x) for x in rows]
dots = np.array([np.dot(rows[a], rows[b]) for a, b in indices])
original = dots / np.array([norms[a] * norms[b] for a, b in indices])
assert np.isfinite(original).all()
print(
    json.dumps(
        {"norms": record(norms), "dots": record(dots), "score": record(original)}
    )
)


# Deliberately keep this experiment outside the registered metric.
def reduction():
    n = np.sqrt(np.sum(rows * rows, axis=1))
    # Hold only one row of products at a time.
    return np.concatenate(
        [np.sum(x * rows[a + 1 :], axis=1) for a, x in enumerate(rows[:-1])]
    ) / (n[i] * n[j])


results = reduction()
error = abs(original - results)
assert np.max(error) < 1e-12 and len(error) == 171
times = []
for _ in range(101):
    t = perf_counter_ns()
    repeat = reduction()
    times.append((perf_counter_ns() - t) / 1e6)
    assert repeat.tobytes() == results.tobytes()
print(
    json.dumps(
        {
            "score": record(results),
            "changed": int(np.count_nonzero(error)),
            "maximum": float(error.max()),
            "median_ms": median(times),
        }
    )
)
