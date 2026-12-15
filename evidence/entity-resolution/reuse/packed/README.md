# Verified cosine measurements on the saved fit

The same Linux VM compared two VIPER revisions with [BAMI 504b98a](https://github.com/pvd232/bami/commit/504b98af7b51b7d1c39bc0b8194508f868efcf78).
The plan requests all 171 unordered pairs among 19 centers in original row order.
Every measured and independently verified binary64 score matched a direct float64 NumPy calculation on this CPU.

| Median for 171 pairs | [Previous](previous.json) | [Packed](packed.json) |
|---|---:|---:|
| Execute both workers and publish | 75,404.17 ms | 2,054.05 ms |
| Reload and verify | 533.71 ms | 98.34 ms |
| Execute and reload | 75,937.88 ms | 2,152.39 ms |
| Render the reloaded fields in memory | — | 5.08 ms |
| Execute, reload and render | — | 2,157.32 ms |

The old and new runs start at a frozen plan. Each execution starts two fresh
Python processes. The packed version certifies a complete bank in each process
and shares an authenticated file observation across execution and reload.
Plan construction and writing the SVG are outside the timer. The median of
the total is calculated from each run's total. Seven packed runs preceded
three previous runs on one VM. The observed 35.28× improvement covers the
combined changes. It gives no isolated estimate for any one optimization.

## Where the time goes

In an isolated worker test the first initialization took 553.79 ms. The next
nine had a median of 107.21 ms with the checker identity already pinned.
These timings include source, code and assignment checks plus bank admission.
The [prototype](https://github.com/pvd2112/viper/commit/bdb959aff158fd0293a4fd5130f61596abe8fc10)
used a narrower scope with a resident runtime and preloaded loader.

| Warm computation for 171 pairs | Median |
|---|---:|
| NumPy, convert and normalize per pair | 1.966 ms |
| NumPy, reuse float64 vectors and norms | 0.338 ms |
| BAMI metric on prepared arguments | 0.417 ms |
| BAMI metric with typed outcomes | 0.825 ms |

The warm timings use 12 rotating rounds of 40 sweeps per variant. All keep
the same scalar dot product and division order. The BAMI metric is 4.71×
faster than the direct loop. Prepared NumPy takes 0.079 ms less per sweep.
The warm measurements exclude worker startup, verification and storage.
A useful next experiment would isolate interpreter startup, imports, hashing
and publication before changing the numerical kernel.

## Reproduce

Use a Linux CPU environment with Lean 4.28.0 and the [recovered BAMI fit](https://github.com/pvd232/bami/blob/504b98af7b51b7d1c39bc0b8194508f868efcf78/README.md#verified-center-comparison).
The runs used Python 3.14.6 and NumPy 2.5.5. The JSON files record the
runtime, controls, checker digests and individual samples. Set `BAMI` to
the BAMI checkout and activate its locked environment. Set `PACKED` and
`PREVIOUS` to VIPER [6aa235d](https://github.com/pvd232/viper/commit/6aa235d5233ca412954fe9981bf318d900234c68)
and [b54a7e5](https://github.com/pvd232/viper/commit/b54a7e54f6245d237185b02705329009f7d573bc).
Run [sweep.py](sweep.py) from this directory with the original
`BAMI_SAVED_RUN` and a fresh `OUT` directory. The script measures locally
built binaries. Production runs require an independently trusted digest.

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
export OUT="$(mktemp -d)"
for variant in packed previous; do
    checkout="$PACKED"
    if [ "$variant" = previous ]; then checkout="$PREVIOUS"; fi
    (cd "$checkout/lean" && lake build probe CertifiedEntry) || exit 1
    export PYTHONPATH="$checkout/src:$BAMI/src"
    export VIPER_CHECKER="$checkout/lean/.lake/build/bin/probe"
    python sweep.py "$variant" > "$OUT/$variant.json" || exit 1
done
```

[overview.py](overview.py) renders the separate [summary matrix](https://github.com/pvd232/bami/blob/504b98af7b51b7d1c39bc0b8194508f868efcf78/reports/verified-centers-2026-12-15/centers.svg)
from the archived CLI run `01M9WDRCT8PK2A5E7Q05GQG56C` under
`report-bitwise/`. It requires observations with SHA-256
`01cd39eea953b58340a096ba569a27b713b103ec95391193a6bb5a281f41faae`.
The raw fit and original execution records stay outside the repository.
