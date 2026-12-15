# When can a metric reuse certified inputs?

The theorems in [CertifiedEntry.lean](CertifiedEntry.lean) apply to a fixed admitted source, checker and observation function. They extend the [delivery model](../../../contracts/entity-resolution/Delivery.lean) as a research experiment. The approved [D2 rules](../../../contracts/entity-resolution/D2.md) still govern the production path.

## What can move to initialization

A private immutable bank contains the argument, source key and original row witness for every initialized slot. The initializer must check the slots against the authenticated source. It can prepare a value once if the result equals the declared pure preparation applied to that slot's argument. A later request can choose only members of that bank. Each choice supplies the current parameter name and leaves the key, witness and argument together.

- `inherited_hits` proves that every such choice inherits its original successful witness check. The proof allows repetition and reordering.
- `entryFromBank_eq` removes the per-value checker. It preserves the precise entry result, including rejection. The new call still checks the actual, planned and reported scope, nonempty request, unique names, ordered role and key assignments, signature and joint rule.
- `prepared_score_eq` proves that scoring previously prepared inputs equals checking every witness and preparing the arguments again. It assumes a fixed pure preparation and scoring function. It leaves floating-point equivalence between different algorithms as a separate obligation.

## What a fixed call can skip

`freeze_rejects_iff` proves that initialization fails exactly when full entry would fail. On success, `FrozenInputs` ties the prepared list to that particular call, slot assignment and preparation function. For any fixed pure scoring function, `frozen_score_eq` proves that scoring the stored list yields the same result as checking every witness, checking all binding and signature rules and preparing every argument again. The score can read the prepared list directly.

The distinction matters for cosine. Reversing the left and right keys can preserve the number and change the measurement. A request for the reversed pair requires its own authorization and assignment. The runtime must prevent the first call's frozen decision from being used for that second request.

Coverage of every source key is necessary for a complete lookup claim under [Coverage.lean](../../../contracts/entity-resolution/Artifact/Coverage.lean). An individual call needs certified rows for its own picks. A missing required key must stop the call. A stale bank, a changed interpretation or a different computation policy requires a fresh decision. A Python implementation must enforce bank membership, immutability, the same observation and actual argument delivery, including the identity of the owning worker. Each invocation still needs its own occurrence record.

## Timed experiment

The CPU worker ran Python 3.14.6 and NumPy 2.5.5 with one OpenBLAS thread. One sweep evaluates all 171 unordered pairs in the saved bank of 19 rows and 2,000 columns. The benchmark starts with the original bytes in memory and the checker pinned. Each checked trial pays for a fresh worker, a compiled Lean check of every key, snapshot creation and float64 preparation. It then repeats the computation on the same inputs, without caching scores. It compares each trial's final sweep with the scalar reference as float64 bits.

| Method | 1 sweep, ms | 1,000 sweeps, ms |
|---|---:|---:|
| Scalar NumPy | 1.519 | 1,268.038 |
| One certification and batched dot products | 180.621 | 289.996 |
| Same batched NumPy without certification | 0.219 | 101.988 |

Each entry is the median of five trials in rotating order. The [first run](amortization.json) yielded 4.37× over the scalar loop at 1,000 sweeps. A [repeat](repeat.json) with the [reproduction script](benchmark.py) yielded 4.22×. The 1,000 sweeps deliberately reuse the identical bank. For this fixed deterministic workload a consumer could also reuse the final scores. The measurement isolates arithmetic and certification. It excludes the live delivery checks, per-occurrence evidence, storage, and independent rerun.

A separate [startup experiment](comparison.json) varied the Lean executable on the same CPU. The prototype used the pinned JSON parser and basic data modules as local modules and imported Init in the resolution file, allowing the compiler to select runtime-only initialization. Median empty-frame time fell from 43.24 to 4.89 ms and verified pair time including cosine from 105.50 to 72.17 ms. The experimental build stays outside the review candidate and the timings above.

## Reproduction

From the [model directory](../../../contracts/entity-resolution/), build Delivery with `lake build Delivery` and check the new file with `lake env lean ../../evidence/entity-resolution/reuse/CertifiedEntry.lean`. The VM also replayed the compiled Delivery and CertifiedEntry modules with the Lean kernel. The new entry and score theorems depend on `propext` and `Quot.sound`.

Use the VIPER checkout at [c7b0a96](https://github.com/pvd232/viper/commit/c7b0a96f0391511ad311500152ae2f1dd1344724) and the BAMI decoder from [#6](https://github.com/pvd232/bami/pull/6). Build the probe with `lake build probe` in the VIPER Lean project. From this evidence directory run the following command with the two packages on the Python path. The original fit stays outside Git.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python benchmark.py "$BAMI_ROOT" "$CONTROL_FIT" "$VIPER_ROOT/lean/.lake/build/bin/probe"
```
