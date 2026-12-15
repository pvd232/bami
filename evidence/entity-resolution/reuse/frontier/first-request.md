# First request and portable score certification

[VIPER #63](https://github.com/pvd232/viper/pull/63) changes the Lean checker. The [Python changes in #62](README.md) handle repeated evidence and run independently. BAMI's installed checker stays pinned to the merged build. These experiments assigned a separate digest to the test checker on each host.

## Where the first request goes

[Six instrumented sessions on M1](mac-first.jsonl) and [six on a second EPYC VM](linux-first.jsonl) used the Python candidate and original checker. The [profiler](first.py) adds timestamps in a temporary copy of the worker. Values below are median elapsed milliseconds. The two workers run concurrently. Their component times overlap and medians are independent.

| Scope | M1 | Linux |
|---|---:|---:|
| Full first diagnostic | 437.91 | 678.32 |
| Parent waiting for both workers and decoding their replies | 274.69 | 511.14 |
| Parent numerical probe after both workers | 149.22 | 131.97 |
| Measurement worker launch through module entry | 42.73 | 29.19 |
| Measurement worker module initialization | 119.12 | 317.55 |
| Measurement worker initialization including bank certification | 66.24 | 73.59 |
| Measurement worker scoring | 43.95 | 58.21 |
| Verification worker module initialization | 119.00 | 328.18 |

The numerical probe was faster on Linux in this run. The larger cold gap lies in Python startup. Module initialization alone took about 200 ms longer in each of two overlapping workers. A separate single-process import control reproduced the direction. In three runs of `python -X importtime -c 'import viper._workers.diagnostic'`, the cumulative median for the worker module was 124.42 ms on [M1](mac-imports.jsonl) and 262.59 ms on [Linux](linux-imports.jsonl). The import of `viper._diagnostic` including its dependencies took 83.52 and 181.53 ms respectively. The files store self and cumulative microseconds for selected modules. Nested imports overlap. These one-time costs are separate from the [warm worker interval](README.md#where-the-remaining-time-goes).

## Two changes to Lean

[Portable.dot_eq_dotLoop](https://github.com/pvd232/viper/blob/45e3552c67d1d72eafa7d272491558e27d7db32a/lean/Portable/Cosine.lean) justifies a compiler rewrite. An integer accumulator consumes each product immediately. The proof generalizes over both the second list and the initial accumulator and preserves the exact result even for unequal lengths.

[checkRanges_eq](https://github.com/pvd232/viper/blob/45e3552c67d1d72eafa7d272491558e27d7db32a/lean/Portable.lean) proves that a split followed by conjunction has exactly the sequential verdict. Prepared rows are shared read-only. Each range of 32 claims or more can split, to a maximum depth of two. The first half receives ⌊length / 2⌋ claims. The induction uses the full prefix and suffix, including the extra claim on an odd split.

An early prototype compiled into a serial check because the short-circuit branch delayed the task launch. A separate join function keeps the fork ahead of work on the other half in the inspected Lean 4.28.0 build. Lean proves the verdict. Scheduling, compiler behavior and speed remain empirical.

## Paired test of the checker

Both arms use #62's Python source. Only the checker and its required identity change. The full runs use four matched sessions per arm with process launch, independent scoring, checked publication, authenticated reload and SVG generation. The isolated measurement times 16 fresh numerical probe calls per arm, including launch and shutdown. Construction of the source and claims occurs before that timer.

| Host | Original numerical check | Parallel check | Original first request | Parallel first request |
|---|---:|---:|---:|---:|
| [M1](mac-compare.jsonl) | [153.62 ms](mac-score.jsonl) | 95.87 ms | 467.99 ms | 394.16 ms |
| [Linux](linux-compare.jsonl) | [122.00 ms](linux-score.jsonl) | 61.12 ms | 585.93 ms | 526.98 ms |

The Linux run used another E2-standard-8 with four EPYC 7B12 guest cores, two threads per core and KVM. Both machines used the same locked Python and NumPy versions as the [single-request runs](README.md#single-requests). Compare variants within each experiment. Differences between runs reflect host and timing variability. Warm portable requests reuse an accepted numerical decision, so the faster checker primarily helps the first request and independent replay.

## CPU tradeoff

[The CPU probe](utilization.py) times one fresh checker with `perf_counter_ns` and measures the change in child user plus system CPU time with `getrusage`. Each row is a median of four observations. The setting controls Lean's worker pool. The caller can also execute work.

| Configuration | [M1 elapsed](mac-utilization.jsonl) | M1 CPU | [Linux elapsed](linux-utilization.jsonl) | Linux CPU |
|---|---:|---:|---:|---:|
| Original checker | 148.52 | 145.28 | 118.39 | 117.62 |
| Candidate, LEAN_NUM_THREADS=1 | 131.09 | 160.70 | 94.45 | 113.84 |
| Candidate, LEAN_NUM_THREADS=2 | 107.59 | 176.15 | 75.41 | 114.60 |
| Candidate, LEAN_NUM_THREADS=4 | 91.46 | 180.15 | 66.85 | 131.31 |

On this Linux VM, going from two to four saved 8.56 ms elapsed for 16.71 ms extra CPU. Two is a reasonable option under contention. Four gave the lowest latency tested. The implementation leaves the process environment under caller control.

## Verification and reproduction

All 171 binary64 words matched the original reference in both workers on both sides of every full comparison. Each compiled checker rejected the synchronized one-bit corruption. The experimental builds accepted 4,032 synthetic claims, including 250 zero norms, and rejected 16 coordinated corruptions each. [Mac output](mac-attack.txt) and [Linux output](linux-attack.txt) include the same digest of the synthetic claims.

The [compiled checker tests](https://github.com/pvd232/viper/blob/45e3552c67d1d72eafa7d272491558e27d7db32a/tests/test_portable_cosine.py) exercise widths 31, 32, 33, 63, 64 and 65 and reject corruptions at both ends of every range of a 65-claim batch. The Mac passed 88 tests with `python -m pytest -q tests/test_portable_cosine.py tests/test_documentation.py tests/test_documentation_shell.py`. Both hosts ran `lake build probe` and `lake env leanchecker -v Portable.Cosine Portable Probe`. The Mac also replayed 25 modules and reproduced the occurrence schema. [All 16 GitHub checks](https://github.com/pvd232/viper/actions/runs/49607411802) passed.

Use [the locked setup](README.md#reproduction) and a clean scratch directory. Set `VIPER` to #62, `CLAIMS` to #63, `BAMIROOT` to the BAMI checkout and `host` to mac or linux. Keep the original checker installed in the BAMI environment. Build the alternative separately.

```bash
export HOMEBASE="$(mktemp -d)" host VIPER BAMIROOT
cp "$E"/*.py "$E/suite.sh" "$HOMEBASE/"
cp -R "$CLAIMS/lean" "$HOMEBASE/shard"
(cd "$HOMEBASE/shard" && lake build probe && lake env leanchecker -v Portable.Cosine Portable Probe)
export PYTHONPATH="$VIPER/src:$BAMIROOT/src" OUT="$HOMEBASE/first-out"
mkdir -p "$OUT"
for i in 1 2 3 4 5 6
do
    python "$HOMEBASE/first.py"
done
bash "$HOMEBASE/suite.sh"
export CANDIDATE="$HOMEBASE/shard/.lake/build/bin/probe"
python "$HOMEBASE/utilization.py"
```

[variant.py](variant.py) derives an experimental pin from the freshly built binary. This measures an identified test build. Production deployment requires an independently approved pin per platform and the corresponding library version. The stored benchmark evidence contains timings, hashes and test outcomes only.
