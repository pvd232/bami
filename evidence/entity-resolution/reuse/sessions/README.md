# Reusing diagnostic workers

The Linux VM ran four paired trials per workload on the same 19 × 2,000
control fit. One sweep scores all 171 pairs twice, writes its own record,
authenticates it on reload and renders the measured fields in memory.

| Workload | #57 per sweep | #58 per sweep | Speedup |
|---|---:|---:|---:|
| One request with two fresh workers | 2,238.03 ms | 1,627.45 ms | 1.38× |
| Eight requests sent one at a time | 1,886.33 ms | 247.87 ms | 7.61× |
| One predeclared group of 32 | 93.59 ms | 74.71 ms | 1.25× |

For eight successive requests, the median total fell from
15.09 s to 1.98 s.
These totals include worker startup and shutdown. The previous API
shared file checks but relaunched both workers for each request. The
new API uses `diagnostics.session(reuse_workers=True)` for this workload.
For 32 owners known in advance, both versions use `execute_many` once.

In four additional sessions of 32 sequential requests each, the median
warm sweep took **40.71 ms**. That figure excludes the first request and
session teardown. All 155,952 measured and independently verified scores in
these experiments matched direct scalar NumPy bit for bit.

## How to read the measurements

The [driver](bench.py) alternates candidate-first and baseline-first trials
through the shell loop below. For each [paired trial](data.jsonl), divide
total elapsed time by the number of owners, then take the median across
the four trials for that revision. Ratios divide the two medians.
The [additional trials](extra.jsonl) use the median of each session's
last 31 elapsed times, then the median across sessions.

Each step stores execution and publication, reload, rendering, and total
milliseconds in that order. Median warm component times were
26.05, 10.66 and 3.59 ms.
`close_ms` is the residual including context entry, bookkeeping and shutdown.
Plan creation, owner allocation, baseline arithmetic, benchmark assertions
and writing the SVG stay outside the timer.

The [worker profile](../batches/phases.py) ran separately on each revision.
In one-sweep mode the median import time per child went from
[1060.84 ms](base.jsonl) to [610.39 ms](phase4.jsonl).
The child processes overlap. The [arithmetic control](kernels.json) took
1.708 ms for direct NumPy, 0.310 ms for
prepared NumPy and 0.373 ms for the prepared metric.
The large speedup above measures worker reuse and verification overhead.

## What stays checked

[Batch.run_append and anchored_iff](https://github.com/pvd232/viper/blob/2f40617b45e3b9fd55cefc725425bc6d5c43b10c/lean/Batch.lean) describe the
fixed-plan split and bitwise agreement against the first result.
Each request has new owners and two execution IDs per owner. The worker
keeps the same prepared objects and receives only subsequent authorizations.
The parent rechecks all ordered bindings, outcomes and the authenticated
source before using a previous numerical decision. The trusted reference
retains the first execution and digest for later replay. Distinct sessions
have independent first results. [The proof scope](https://github.com/pvd232/viper/blob/2f40617b45e3b9fd55cefc725425bc6d5c43b10c/docs/explanation/lean-provenance.md)
explains remaining assumptions about statelessness and runtime fidelity.

[Tests](https://github.com/pvd232/viper/blob/2f40617b45e3b9fd55cefc725425bc6d5c43b10c/tests/test_bound_measurement.py) cover instrumented object and
process identity, crashes, timeouts, stale replies, drift and substitution.
The saved-fit consumer suite ran on BAMI #8 with the
[existing adversarial test adjustment](../batches/consumer-test.patch).
All 67 tests passed. The library version is pinned in each plan. The
benchmark supplied each version its own installed package metadata.
The approved Linux checker digest stayed the same for both versions.

The two additional full-fit runs used absolute tolerance and attribution.
Their reference digests, 171 original fields, execution IDs on the rendered
SVG, score text and ordinals were checked against the recorded data.
Both runs agreed with the saved reference down to the binary64 words.
They are excluded from the timed score count.

## Reproduction

Use the [saved fit on BAMI #8](https://github.com/pvd232/bami/blob/504b98af7b51b7d1c39bc0b8194508f868efcf78/README.md#verified-center-comparison)
and activate its Python 3.14.6 environment. The machine was a Linux
`e2-standard-2` with NumPy 2.5.5 and Lean 4.28.0. Set `D` to a directory
containing [base](https://github.com/pvd232/viper/commit/84369298ae90e6ce64a1d8407405583d84f74f19)
and [candidate](https://github.com/pvd232/viper/commit/2f40617b45e3b9fd55cefc725425bc6d5c43b10c)
source trees by those names, plus the recovered fit as `run`. Set `BAMI`
to the BAMI checkout and `EVIDENCE` to this directory. The following Bash
commands write fresh timings outside Git.

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
export OUT="$(mktemp -d)" BAMI_SAVED_RUN="$D/run"
export VIPER_CHECKER="$D/base/lean/.lake/build/bin/probe"
export APPROVED_CHECKER_SHA256=bf4c9eb0d34bf1444e12846d76e43f8b0e6f59e4509850d174687f81c2b9c10b
for tag in base candidate; do
    uv pip install --no-deps --target "$OUT/lib-$tag" "$D/$tag"
    (cd "$D/$tag/lean" && lake build probe CertifiedEntry Occurrence Batch StageProvenance MetricAddress)
    echo "$APPROVED_CHECKER_SHA256  $D/$tag/lean/.lake/build/bin/probe" | sha256sum -c -
done
cd "$BAMI"
for round in 0 1 2 3; do
    if (( round % 2 )); then order="base candidate"; else order="candidate base"; fi
    for tag in $order; do
        export PYTHONPATH="$D/$tag/src:$OUT/lib-$tag:$BAMI/src"
        mode=fresh
        if [ "$tag" = candidate ]; then mode=resident; fi
        python "$EVIDENCE/bench.py" fresh 1 >> "$OUT/data.jsonl"
        python "$EVIDENCE/bench.py" "$mode" 8 >> "$OUT/data.jsonl"
        python "$EVIDENCE/bench.py" batch 32 >> "$OUT/data.jsonl"
    done
done
for round in 0 1 2 3; do
    python "$EVIDENCE/bench.py" resident 32 >> "$OUT/extra.jsonl"
done
```
