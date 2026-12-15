# Portable cosine in the diagnostic pipeline

[VIPER #61](https://github.com/pvd232/viper/pull/61) and [BAMI #9](https://github.com/pvd232/bami/pull/9) add `portable_cosine` as an explicit plan policy. The reference is the nearest binary64 representation of the exact cosine of the original finite binary32 vectors. Ties go to the even significand. An exact zero score is +0.0. A zero norm has the unique outcome `zero_norm`.

## What is certified

[Portable.numerical_iff](https://github.com/pvd232/viper/blob/98a93d281ff8bd4e3b2f9bf7a83f8109083fb441/lean/Portable/Cosine.lean) characterizes the rounding decision using integer comparisons. [Portable.certified_parity and reuse_iff](https://github.com/pvd232/viper/blob/98a93d281ff8bd4e3b2f9bf7a83f8109083fb441/lean/Portable.lean) bind the result to the admitted bank and ordered keys. [Probe.portable_sound](https://github.com/pvd232/viper/blob/98a93d281ff8bd4e3b2f9bf7a83f8109083fb441/lean/Probe.lean) connects the accepted frame to these decoded claims.

The [verifier](https://github.com/pvd232/viper/blob/98a93d281ff8bd4e3b2f9bf7a83f8109083fb441/src/viper/_verification/diagnostic.py) checks every authorization, origin, execution, ordinal, field, binding and outcome before consulting the session decision. Reuse requires the same plan digest, checker observation, distinct ordered bindings, row positions, tags and both outcome words. A fresh process re-establishes the numerical decision. Trusted inputs include the expected plan, the stored reference and the approved checker identity. The host must faithfully read, encode, deliver and record the declared data. Cross-host equality concerns the scores for the same ordered inputs. Each host keeps its own runtime, executable pin and evidence.

The [general criterion](MetricReuse.lean) proves that exact equality to a first accepted outcome replaces a numerical check precisely when each fixed input has at most one accepted outcome. Existence requires a separate proof. For a looser comparison, prove both coverage of every admissible alternative and preservation of acceptance. The file instantiates the exact criterion for cosine and gives a machine-checked counterexample for absolute tolerance. These results leave metric execution and occurrence checks in place.

## Cross-platform tests

[Raw-word comparison](records.txt) verified the 171 ordered bindings and every plotted value from the two-worker records. For IDs 13 and 15 both portable runs returned **0.8998083548180013**. Local BLAS returned 0.8998083548180011 on M1 and 0.8998083548180015 on EPYC. BLAS disagreed across hosts on 138 pairs. The portable values differed from 141 Mac and 150 Linux BLAS results. This policy intentionally specifies one rounding of the exact cosine.

Both hosts returned the same SHA-256 over the 171 big-endian binary64 words in source order.

```text
ba6912ba1fcf1a490d6119cfe4101552271a99cd477b4a4a3853115f0c26b42e
```

The [stress test](challenge.py) covered 4,032 ordered pairs from 64 signed, extreme, subnormal, cancelling and random inputs, including 250 zero-norm cases. [Mac](mac-challenge.txt) and [Linux](linux-challenge.txt) accepted identical claim bytes and rejected 16 synchronized one-bit alterations apiece. With Linux flush-to-zero enabled, the old float predicate misclassified the smallest subnormal. A [fresh process](flush.py) [accepted the correct record](flush.txt) using integer zero detection.

## Latency per request

The [driver](measure.py) uses 19 programs with 2,000 coordinates and 171 distinct comparisons. Each request includes both executions, publication, authenticated reload and SVG construction in memory. Excluded work includes building the plan, making owner IDs, writing the SVG, session shutdown and the driver's independent assertions. First requests include worker launch and certification. Warm requests stay in the same two-worker session. Each worker executes all calls and each owner has new evidence.

| Host | Policy | First request | Warm execution and publication | Reload | SVG | Warm total |
|---|---|---:|---:|---:|---:|---:|
| [M1](mac-final.jsonl) | bitwise | 290.32 | 6.48 | 2.72 | 1.23 | 10.59 ms |
| M1 | portable | 446.55 | 5.81 | 2.69 | 1.22 | 9.89 ms |
| [EPYC](linux-final.jsonl) | bitwise | 363.96 | 14.70 | 5.42 | 2.14 | 23.04 ms |
| EPYC | portable | 510.82 | 13.56 | 5.41 | 2.12 | 21.34 ms |

Four sessions per policy ran in balanced order, each with 32 successive requests. Each entry is a median of session medians. Warm statistics omit the first request. Independent medians can differ from the sum. The Mac used arm64, the E2 Linux VM used an AMD EPYC 7B12 under KVM. Both used CPython 3.14.6, NumPy 2.5.5, pinned VIPER 0.7.6b5 and single-threaded BLAS. The Mac used the direct launch path. Remote background launches on the Mac also slowed the independent Python control substantially, so they were excluded from direct-launch comparisons.

## Where the gap appears

In a [separate profile](profile_portable.py), the [Mac](mac-portable.jsonl) spent 7.50 of 9.89 ms on the parent's main thread. [Linux](linux-portable.jsonl) spent 14.65 of 21.62 ms there. The additional 7.15 ms of main-thread CPU time accounts for about 61% of the 11.73 ms profiled gap. The remainder includes waiting for workers, reply processing in other threads and scheduling. Worker exchange overlaps those categories.

| Exclusive parent interval | M1 | EPYC | Difference |
|---|---:|---:|---:|
| Worker request through decoded replies | 2.52 | 7.09 | 4.58 ms |
| Evidence and binding checks across both passes | 1.86 | 4.18 | 2.31 ms |
| Other execution and publication | 1.71 | 2.86 | 1.15 ms |
| Reading and parsing the record | 1.06 | 2.19 | 1.14 ms |
| Checking code and configuration | 1.32 | 2.37 | 1.05 ms |
| SVG construction | 1.23 | 2.10 | 0.87 ms |

A [CPU placement experiment](placement.py) fixed the parent on a third guest core. Worker siblings took 21.70 ms and separate guest cores took 20.35 ms. Free scheduling took 21.18 ms. See [actual placements](addresses.jsonl) and [measurements](placement.jsonl). Guest affinity leaves the host scheduler uncontrolled. Hardware, virtualization, host load and OS all differ. A pure OS effect remains unidentified.

The earlier bitwise [Mac](mac-explain.jsonl) and [Linux](linux-explain.jsonl) profiles gave 13.20 and 30.94 ms on b4. A control loop over 171 dot products accounted for 0.12 and 0.18 ms. The b5 encoding uses schema order and avoids constructing a sorted Python object tree for each plan and record. Its corresponding [Mac](mac-direct.jsonl) and [Linux](linux-fast.jsonl) profiles gave 10.61 and 21.82 ms. Use the uninstrumented table for the final candidate. These before-and-after timings include host variation.

## Throughput

The same [driver](measure.py) can group independent owners with `execute_many` and `reload_many`. Four sessions per width measured one cold group and 32 further owners per session. Every owner retained two execution IDs, an original record and an SVG.

| Owners per group | [M1 per owner](mac-groups.jsonl) | [Linux per owner](linux-groups.jsonl) | Linux group latency |
|---:|---:|---:|---:|
| 4 | 7.41 ms | 13.87 ms | 55.48 ms |
| 8 | 6.80 ms | 13.00 ms | 104.01 ms |

The 13.50 ms single-request goal stays open. The next trial should measure the cost of rebuilding typed replies and re-reading the record separately. A session may reuse a decoded object only after authenticating the original bytes and proving the equivalence of the reused observation. Independent reload must keep its own full checks.

## Reproduction

Use [BAMI b7ddcc7](https://github.com/pvd232/bami/blob/b7ddcc794170267798af2efc5baee8c568ed54bc/README.md#verified-center-comparison) with the recovered fit, the matching [VIPER 98a93d2](https://github.com/pvd232/viper/commit/98a93d281ff8bd4e3b2f9bf7a83f8109083fb441) checkout and the specified threading controls. Set `EVIDENCE` to this directory, `OUT` to an empty local output directory and `VIPER` to the VIPER checkout. Use the locked BAMI environment for the commands below. The stress and flush probes use VIPER's test fixtures. The latter targets Linux x86-64.

```bash
export PYTHONPATH="$VIPER:$PWD/src"
python -m pytest -q tests
for policy in bitwise portable_cosine portable_cosine bitwise portable_cosine bitwise bitwise portable_cosine
do
    python "$EVIDENCE/measure.py" "$policy"
done
for n in 4 8 8 4 8 4 4 8
do
    GROUP_SIZE=$n python "$EVIDENCE/measure.py" portable_cosine
done
python "$EVIDENCE/profile_portable.py"
python "$EVIDENCE/challenge.py"
python "$EVIDENCE/flush.py"
cd "$VIPER/lean"
lake build probe Diagnostic Portable
lake env lean "$EVIDENCE/MetricReuse.lean"
```

Run `python measure_summary.py` in this directory for the tables. [compare_records.py](compare_records.py) expects the two local report stores and their Linux counterparts under `linux/`. The [earlier profiler](explain.py) uses [bench.py](../sessions/bench.py) and [trace_workers.py](../cores/trace_workers.py) on its import path. Only summaries, measurements and probes are checked in. The saved fit and observation files stay in the project result store.

## Candidate validation

[All 16 GitHub checks](https://github.com/pvd232/viper/actions/runs/49598228278) passed on VIPER `98a93d2`, including all eight integration shards and their coverage check. The following commands used the project interpreter in each checkout.

| Checkout and command | Result |
|---|---|
| VIPER `python -m pytest -q tests/test_{portable_cosine,bound_measurement,bound_verification,diagnostic_visualization,diagnostic_stage,diagnostic_imports,entity_resolution}.py` | 100 passed on macOS |
| VIPER `python -m pytest -q tests/test_portable_cosine.py tests/test_documentation.py tests/test_documentation_shell.py` | 88 passed on macOS, overlapping the focused suite |
| BAMI `uv lock --check` and `python -m bami.diagnostics.checker` | Pinned source lock and executable digest matched on both hosts |
| BAMI `python -m pytest -q tests` | 71 passed on Linux |
| BAMI `python -m pytest -q tests/programs` | 55 passed on macOS |
| BAMI `ruff check src/bami/diagnostics tests/programs/test_bound_cosine.py scripts/verify_center_cosine.py` | Passed on Linux |
| BAMI `pyrefly check --python-interpreter-path "$(command -v python)" src/bami/diagnostics tests/programs/test_bound_cosine.py scripts/verify_center_cosine.py` | Zero errors on Linux. PyYAML lacks type stubs. |

In VIPER's Lean directory the following checks replayed 25 modules and reproduced the observation schema on both systems.

```bash
lake build probe CertifiedEntry Occurrence Batch StageProvenance MetricAddress Portable.Rounding Portable.Cosine Portable
lake env leanchecker -v Resolution Artifact Profiles.ControlFit Wire WireProof Delivery CertifiedEntry MetricSignature Bridge Diagnostic PackedFit FrameCodec Probe Occurrence Batch StageProvenance MetricAddress Portable.Rounding Portable.Cosine Portable
lake env lean --run Occurrence.lean | diff -u ../src/viper/_occurrence.py -
```

The final macOS `make check` completed with 1149 passed, 4 skipped, 548 deselected, 18 subtests passed.
