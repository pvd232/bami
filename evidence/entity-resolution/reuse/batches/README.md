# Cost of reusing a certified bank

For 32 sweeps of the same plan, keeping both workers alive reduced median wall time
from **1,942.4 ms to 98.8 ms per sweep**. Each sweep measures all
171 pairs, independently verifies the same 171 results, saves a distinct record,
reloads it and renders an SVG in memory. The group returned after a median of
3.16 seconds. The per-sweep cost describes throughput. A single interactive
request still pays for worker startup.

## Same plan, two ways to run it

[VIPER #57](https://github.com/pvd232/viper/pull/57) at [8436929](https://github.com/pvd232/viper/blob/84369298ae90e6ce64a1d8407405583d84f74f19/src/viper/diagnostics.py)
and [BAMI #8](https://github.com/pvd232/bami/blob/504b98af7b51b7d1c39bc0b8194508f868efcf78/src/bami/diagnostics/saved_fit.py) ran on one Linux
`e2-standard-2` VM. Each path shared file digests within a trial and used
the bitwise policy. The separate path launched two workers for each sweep.
The grouped path launched two for the entire group. Each worker independently
certified the 19-row bank and all ordered assignments once. Verification ran the
first sweep last, then restored caller order.

| Sweeps | Separate ms/sweep | Grouped ms/sweep | Speedup | Separate CPU ms/sweep | Grouped CPU ms/sweep |
|---:|---:|---:|---:|---:|---:|
| 1 | 2,362.77 | 2,298.14 | 1.03× | 4,018.88 | 3,919.80 |
| 2 | 2,145.62 | 1,212.14 | 1.77× | 3,751.65 | 2,070.67 |
| 4 | 2,048.20 | 600.25 | 3.41× | 3,733.82 | 1,017.68 |
| 8 | 1,991.13 | 318.38 | 6.25× | 3,665.88 | 519.32 |
| 16 | 1,965.26 | 167.30 | 11.75× | 3,605.37 | 270.77 |
| 32 | 1,942.36 | 98.78 | 19.66× | 3,586.86 | 155.92 |

[Raw timings](samples.jsonl) contain four paired trials per size, alternating
which path ran first. Each column uses its own median. Speedup divides the
two median wall times. CPU sums parent and child user and system time.
Plan construction, allocation of owner names, reference arithmetic, test
assertions and writing the SVG are outside the timer. At size one the two
APIs use the same path. Differences there reflect measurement variability.

At 32 sweeps the grouped phase medians were 85.75 ms for execution
and publication, 8.94 ms for authenticated reload and 3.84 ms
for drawing per sweep. Records fell from 90,288 bytes in the
[earlier report](https://github.com/pvd232/bami/blob/504b98af7b51b7d1c39bc0b8194508f868efcf78/reports/verified-centers-2026-12-15/README.md)
to 66,725 bytes here. Deriving each field from the original observation
removed a third copy of each score. Both worker histories remain intact.

## Where initialization time goes

[Separate instrumentation](phases.py) timed each worker in four groups of
each size. The [samples](phases.jsonl) contain elapsed milliseconds. The
medians below pool both workers. Each timed worker completed a single
initialization, assignment check and bank certification. The assignment
and certification rows are parts of initialization. Processes run concurrently.

| Median ms per worker | 1 sweep | 32 sweeps |
|---|---:|---:|
| Import the worker | 843.61 | 783.33 |
| Initialize the plan and bank | 453.50 | 407.62 |
| Check assignments within initialization | 6.37 | 5.46 |
| Certify the bank within initialization | 66.66 | 62.87 |
| Score and build observations | 5.97 | 169.42 |
| Encode the reply | 0.61 | 16.52 |
| Complete child lifetime from the parent | 1,744.31 | 1,713.50 |

The largest measured setup cost was importing the worker. In the single-sweep
profile, imports took 844 ms per worker and bank certification took 67 ms.
This makes loading fewer modules at startup a promising next experiment.
The instrumented launcher recorded timings separately from the main comparison.

For [warm arithmetic](single.json), each of 12 rotating rounds repeated
each variant 40 times on the same VM. Times are per sweep in one process.

| 171 scalar comparisons | Median ms |
|---|---:|
| Direct NumPy, convert and normalize each pair | 1.745 |
| NumPy with prepared vectors and norms | 0.308 |
| BAMI metric on prepared arguments | 0.374 |
| BAMI with typed outcomes | 0.712 |

The prepared metric ran 4.67× as fast as direct NumPy.
Prepared NumPy supplies the control for the cost of the metric interface.
The end-to-end comparison above measures the benefit of grouping verified
jobs. The baseline there is VIPER running separate jobs.

## Correctness checks

The [paired benchmark](batches.py) checked 504 owners, 1,008 distinct worker
execution IDs and 172,368 binary64 results against direct float64 NumPy.
Each observation had the expected ordinal, input roles, keys and original
rows. Every SVG had 171 entries. For IDs 13 and 15, ordinal 105 selected rows
7 and 8 and returned `0.8998083548180015`. Each occurrence belongs to its
own run, attempt, stage and file.

For three additional CLI runs, we checked all 171 plotted labels, ordinals and
full precision values against their measurements and the earlier saved
bitwise report. All three policies happened to agree exactly here.
Attribution requires only provenance and valid outcomes. Absolute error
permits a difference of up to 10⁻¹². These results apply to this fit and CPU.

| Policy | Run | Observations SHA-256 |
|---|---|---|
| bitwise | `01M9X4C8Z0X8W3B9VCYJDSRABT` | `f6aca7b2581111b82c57ec80855acbccd6dd7de0a90e0317f69a9c1351e0bb85` |
| absolute | `01M9X4CC1GNJ9WSJ644ZG278RA` | `4cd813732cbae9aa9edf898c50251c04b002243c020e3d232a2bc6d898c8dfa9` |
| attribution | `01M9X4CFH73HNYG8KHJCPWNCDD` | `5f5b706da9b7e370f096f1e21b4c65139bb501aba5902a67d171b26d8b7aca05` |

The [consumer test patch](consumer-test.patch) targets the original
observations for the duplicate and reordered ordinal tests. Apply it in a
scratch copy of BAMI #8 for testing with 0.7.6b3. The 0.7.6b2 test targets
the removed copy of the scores. The BAMI metric and loader remain unchanged.

## Reproduce on Linux

Use the [recovered fit](https://github.com/pvd232/bami/blob/504b98af7b51b7d1c39bc0b8194508f868efcf78/README.md#verified-center-comparison)
and its metadata as `BAMI_SAVED_RUN`. Activate BAMI's locked environment
with Python 3.14.6 and NumPy 2.5.5. Set `VIPER` and `BAMI` to the pinned
source directories. The local Lean 4.28.0 build reproduced the approved
Linux checker digest. Run these commands from this directory. The fit,
execution files and SVGs stay outside Git.

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
export OUT="$(mktemp -d)"
(cd "$VIPER/lean" && lake build probe CertifiedEntry Occurrence Batch StageProvenance MetricAddress) || exit 1
uv pip install --no-deps --target "$OUT/lib" "$VIPER" || exit 1
export PYTHONPATH="$OUT/lib:$BAMI/src"
export VIPER_CHECKER="$VIPER/lean/.lake/build/bin/probe"
export APPROVED_CHECKER_SHA256=bf4c9eb0d34bf1444e12846d76e43f8b0e6f59e4509850d174687f81c2b9c10b
python batches.py > "$OUT/samples.jsonl" || exit 1
python ../packed/sweep.py b3 > "$OUT/single.json" || exit 1
python phases.py > "$OUT/phases.jsonl" || exit 1
```

## Validation commands

The [CI run](https://github.com/pvd232/viper/actions/runs/49570683434) ran
`python -m pytest tests -q -m "unit or contract"` with 1,149 passes,
4 skips and 517 deselections. The following focused run in the VIPER
checkout passed 184 tests. The two runs overlap.

```bash
python -m pytest -q tests/test_stage_provenance.py tests/test_bound_measurement.py \
  tests/test_bound_verification.py tests/test_diagnostic_visualization.py \
  tests/test_documentation_reference.py tests/test_inspection.py \
  tests/test_verification_acceptance.py tests/test_runtime_boundary.py \
  'tests/test_run_execution.py::test_verified_reuse_skips_stage_process[manual]' \
  tests/test_documentation.py
```

For the BAMI consumer run, use `patch -p1 < "$EVIDENCE/consumer-test.patch"`
from a clean temporary copy of BAMI #8, with `EVIDENCE` pointing to this
directory. Put that copy's `src` after `$OUT/lib` in `PYTHONPATH`.
`python -m pytest -q tests` passed 67 tests with the saved fit and checker.
