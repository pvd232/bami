# Reusing verified evidence in repeated diagnostics

[VIPER #62 at a713d15](https://github.com/pvd232/viper/pull/62) brought the median warm Linux request below 13.50 ms. Each request covers 171 ordered assignments from all unordered pairs of 19 vectors. Both workers call the metric on every assignment. Each owner gets a distinct authorization, two executions, a published file, a verified reload and an in-memory SVG.

The [first-request experiment](first-request.md) isolates Python startup and compares [#63](https://github.com/pvd232/viper/pull/63) with the pinned numerical checker. Both changes are separate review candidates.

## Single requests

| Host and policy | Merged warm | Candidate warm | Merged p95 | Candidate p95 | Merged first | Candidate first |
|---|---:|---:|---:|---:|---:|---:|
| Linux portable | 23.084 | 11.083 | 29.438 | 15.134 | 591.021 | 599.743 |
| M1 portable | 10.046 | 4.654 | 13.223 | 5.338 | 458.594 | 441.998 |
| Linux local bitwise | 25.136 | 11.505 | 31.620 | 13.768 | 387.115 | 381.614 |
| M1 local bitwise | 10.361 | 5.019 | 12.935 | 7.307 | 309.075 | 301.683 |

All times are milliseconds. Each variant ran four 32-request sessions per host and policy. Warm time is the median of session medians for requests 2–32. The p95 uses nearest rank across 124 warm requests. First is the median of four first calls, including process launch and certification. Timers exclude plan and owner creation, SVG file output, session shutdown and the driver's independent assertions.

Linux portable met 13.50 ms in **110 of 124** warm requests, up from zero. All four candidate session medians (11.97, 11.18, 10.99 and 10.12 ms) cleared the target. Cold startup and the upper tail remain separate engineering targets.

| Portable interval | Linux merged → candidate | M1 merged → candidate |
|---|---:|---:|
| Execution and publication | 14.620 → 7.868 | 5.992 → 2.951 |
| Authenticated reload | 5.572 → 1.447 | 2.719 → 0.712 |
| SVG | 2.154 → 1.687 | 1.230 → 0.943 |

The intervals use independent medians. The comparison is between two VIPER implementations with the same scientific obligations. A NumPy kernel alone omits the two executions, durable evidence, reload and rendering.

## Where the remaining time goes

Four separate instrumented sessions per host measured exclusive parent intervals. [M1 profile](mac-final-profile.jsonl) and [Linux profile](linux-final-profile.jsonl) give elapsed time and CPU time of the parent main thread, in that order.

| Exclusive warm interval | M1 ms | Linux ms |
|---|---:|---:|
| Worker request through decoded replies | 1.013 | 4.181 |
| Other execution and publication | 1.352 | 2.566 |
| Input checks | 0.760 | 1.640 |
| SVG | 0.939 | 1.668 |
| Evidence verification | 0.310 | 0.796 |
| Reading files | 0.117 | 0.163 |
| Other reload | 0.048 | 0.074 |
| Total measured separately | 4.583 | 11.195 |

The worker interval contributes about 3.17 ms of the 6.61 ms difference (48%). It includes metric execution, cross-process communication, decoding and scheduling. Parent main-thread CPU across the entire request was 3.78 vs 8.16 ms. This overlaps the worker interval. Even eliminating the entire Linux worker interval would leave about 7.0 ms at these medians. Closing the gap also requires reducing work on the parent thread.

Mac used an Apple M1. The Linux host was an E2-standard-8 VM with an AMD EPYC 7B12 under KVM, four guest cores and two threads per core. Both used CPython 3.14.6, NumPy 2.5.5 and a single BLAS thread. CPU, virtualization, host scheduling and OS differ together. [Earlier placement controls](../production/README.md#where-the-gap-appears) show how much guest affinity changed a prior run.

## Group size and memory

A separate [Mac](mac-curve.jsonl) and [Linux](linux-curve.jsonl) series used four sessions per width, each with a first group followed by 32 warm owners (31 for width one). One owner means one complete sweep. Total group time governs when the caller receives the results.

| Owners | M1 group ms | M1 ms per owner | Linux group ms | Linux ms per owner | Linux retained bytes |
|---:|---:|---:|---:|---:|---:|
| 1 | 5.57 | 5.57 | 12.08 | 12.08 | 66,731 |
| 2 | 7.92 | 3.96 | 16.86 | 8.43 | 133,462 |
| 4 | 13.72 | 3.43 | 24.29 | 6.07 | 266,924 |
| 8 | 24.10 | 3.01 | 40.49 | 5.06 | 533,848 |
| 16 | 42.33 | 2.65 | 74.98 | 4.69 | 1,067,696 |
| 32 | 94.18 | 2.94 | 135.31 | 4.23 | 2,135,392 |

Use one for interactive requests. Eight is a useful starting point for independent owners ready together. Moving from eight to 32 reduces Linux time per owner by 16% while increasing group latency 3.34× and encoded storage 4×. On the M1, 16 beats 32 on all three measures. The library leaves grouping to the caller.

[Retention checks](retention.py) count serialized bytes for the last publication, excluding live objects, worker state and the session's growing set of used IDs. Returning to one owner restored the original encoded size on [Linux](linux-retention.jsonl) and [M1](mac-retention.jsonl). Closing the session cleared the published group.

## Correctness boundary

The [Lean model](https://github.com/pvd232/viper/blob/a713d15aa728b07bb90bee6e57d778d6c8acb34c/lean/Batch.lean) extends the [portable score contract](../production/README.md#what-is-certified).

- `reuse_observation` requires a fresh result with the same ordinal, field, ordered role/key/row bindings and exact outcome word or undefined marker.
- `prediction_iff` requires a typed prediction including the new authorization to round-trip. Only a byte-identical complete reply can take that shortcut. A miss takes the validating decoder.
- `body_reuse_iff` allows a previously accepted pair of worker bodies to carry the same decision with the plan, source and checker fixed. Every new envelope and cumulative permit still matter.
- `decode_reuse` preserves a successful decode for identical bytes. Reload reads the authorization and record files and authenticates both. An independent reader recomputes verification.

The host supplies immutability, faithful serialization including signed zero, file observations, delivery and process execution. The session keeps two communication threads and a copy of the most recent publication. The file and wire formats stay unchanged.

The paired benchmark checked **350,208** outcome words across both policies, hosts, workers and builds. Every portable vector matched the [original 171-word reference](../production/records.txt). Local bitwise runs used each host's own BLAS reference. The [driver](breadth.py) also checked execution uniqueness, owners, file sizes, bindings, ordinals, fields and plot counts.

## Reproduction

Run `python summary.py` with assertions enabled here to check the stored digests, counts, group sizes and timings. To repeat the workload, follow [BAMI's locked setup](https://github.com/pvd232/bami/blob/193f35654b2348b0c5d595ac412d0ca78e6c634b/README.md#verified-center-comparison). Use its activated environment in the BAMI root with the original `BAMI_SAVED_RUN` and host checker. The installed baseline is [98a93d2](https://github.com/pvd232/viper/commit/98a93d281ff8bd4e3b2f9bf7a83f8109083fb441). Point `VIPER` at [the candidate](https://github.com/pvd232/viper/commit/a713d15aa728b07bb90bee6e57d778d6c8acb34c), `E` here, and `OUT` at a new absolute output directory. Both variants report 0.7.6b5. The candidate uses its source in the locked environment. These are development measurements.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
unset GROUP_SIZE
mkdir -p "$OUT"
for policy in portable_cosine bitwise
do
    for version in installed final final installed final installed installed final
    do
        export PYTHONPATH="$PWD/src"
        if [ "$version" = final ]; then export PYTHONPATH="$VIPER/src:$PWD/src"; fi
        python -c 'import viper; print(viper.__file__)'
        python "$E/breadth.py" "$policy"
    done
done
export PYTHONPATH="$VIPER/src:$PWD/src"
python "$E/curves.py"
python "$E/retention.py"
for i in 1 2 3 4
do
    python "$E/../production/profile_portable.py"
done
```

Each JSON line in the paired and width runs records the steps in milliseconds as execution, reload, SVG and total. The [width driver](curves.py) fixes the counterbalanced order. The public repository receives the implementation and tests. This private branch holds timing data and scripts. Source arrays and execution files stay in the project store.

## Checks

The VIPER focused suite passed 109 tests on #62 and again on the local combined tree of #62 and #63. Both used the same command.

```bash
python -m pytest -q tests/test_{portable_cosine,bound_measurement,bound_verification,diagnostic_visualization,diagnostic_stage,diagnostic_imports,entity_resolution}.py
```

The local Git tree `a7812e6d7765722ca79797b7a176401c81be3b67` combined commits `a713d15` and `45e3552`. It reproduced the occurrence schema and replayed all 25 Lean modules. It emitted the same Mac checker bytes as #63 alone. The local `make check` fast suite on both #62 alone and the combined tree passed 1,149 tests and 18 subtests with four skips and 557 deselections. Ruff and Pyrefly passed. BAMI passed 71 Linux tests and 55 Mac program tests with the candidate. In VIPER's Lean directory, `lake build Batch probe` succeeded and `lake env leanchecker -v Batch Occurrence Diagnostic Portable Probe` replayed seven modules including both portable arithmetic modules. [All 16 candidate checks](https://github.com/pvd232/viper/actions/runs/49604611490) passed.
