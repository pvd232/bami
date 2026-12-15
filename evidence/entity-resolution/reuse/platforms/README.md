# Warm diagnostic performance on macOS and Linux

For the same saved 19 × 2,000 fit, a warm 171-pair request took **13.50 ms on Apple M1 and 35.97 ms on a two-vCPU E2 VM**. The VM took 2.67 times as long. The largest gap was during execution and publication.

| Median milliseconds | [Mac](mac-locked.jsonl) | [Linux](linux.jsonl) | Linux excess |
|---|---:|---:|---:|
| Execute and publish | 8.58 | 24.34 | 15.76 |
| Authenticate and reload | 3.26 | 7.98 | 4.72 |
| Render SVG in memory | 1.44 | 3.46 | 2.02 |
| Complete warm request | 13.50 | 35.97 | 22.47 |
| First request in a session | 317.79 | 713.67 | 395.88 |

Each host ran four sessions with 32 successive calls to the [driver](../sessions/bench.py). Each call assigned a fresh owner, executed two independent workers, wrote the evidence, authenticated it on reload and rendered the original fields. Take the median of each session's requests 2–32, then the median of the four medians. Each column uses its own median. Setup of the plan, allocation of owner IDs, reference scores, assertions, writing the SVG to disk and session teardown fall outside these step times.

Both platforms used [BAMI](https://github.com/pvd232/bami/commit/a51f6b4b515120e99f3c52d92af90fcad6b96411), [VIPER 0.7.6b4](https://github.com/pvd232/viper/commit/0fe4dd9900a65b3a29de1b44f787497fcb521ffe), Python 3.14.6, NumPy 2.5.5, Pydantic 2.14.4 and one BLAS thread. Linux ran the full locked project on one Intel Xeon core with two hardware threads at 2.20 GHz and OpenBLAS. The M1 used the diagnostic subset of the lockfile and Accelerate. The Mac had other work running. These are observations on two machines. CPU, operating system, BLAS, package inventory and load all varied.

## What accounts for the gap?

A separate [instrumented session](warm_profile.py) timed nested calls. Each entry in the last line of the [Mac](mac-profile.jsonl) and [Linux](linux-profile.jsonl) logs gives median total milliseconds per warm sweep and calls per sweep. These times overlap.

| Operation | Calls | Mac ms | Linux ms |
|---|---:|---:|---:|
| Dispatch, wait for both workers and decode responses | 1 | 3.38 | 12.19 |
| Check worker evidence at publication and reload | 2 | 2.56 | 6.34 |
| Encode the plan, including calls inside verification | 5 | 1.39 | 3.21 |
| Encode the complete measurement record | 1 | 1.19 | 2.86 |
| Read and decode the record | 1 | 1.21 | 3.13 |

Three more sessions per Linux condition gave **34.38 ms** with [ordinary storage](default.jsonl), **34.48 ms** with the [output in memory](tmpfs.jsonl) and **35.64 ms** with [one logical CPU](single.jsonl). Output storage and affinity had small effects here. Both hardware threads still shared one physical core.

**Next target** — reach 13.50 ms or less on Linux at the same verified workload. First rerun with two physical cores, assigning one worker to each, and separate worker arithmetic from reply encoding and decoding. Measure how much time an immutable plan digest can save. Retain the full plan check on untrusted reload, two executions, unique identities and fresh evidence for each request. Report warm latency and cold totals separately. The earlier short 11.2 ms Mac result is a stretch target.

## Numerical agreement

Both workers agreed with direct local NumPy on **43,776 binary64 scores on each host** in the four main sessions. The measured fields, ordinals and ordered bindings aligned across platforms. Comparing the [score words](words.json) between machines found 138 differences in 171 scores, each at most 8.88 × 10⁻¹⁶ after rounding. The original computation already differed across hosts in both norms and dot products. Recording the environment explains which implementation ran.

The separate [reduction experiment](reduction.py) replaced BLAS dots and norms with multiply and sum along the gene axis. All 171 resulting binary64 words matched across [Mac](mac-reduction.jsonl) and [Linux](linux-reduction.jsonl), with 144 differences from each host's original scores. That is evidence for this fit only. The shipped metric keeps its original operations. A portable bitwise specification requires a defined reduction order and an independent argument about floating-point execution.

## Performance claims

[Eight complete requests](../startup/README.md) improved 12.96× against VIPER #57 on the same VM. That experiment measures the benefit of startup and worker reuse. The [kernel controls](../sessions/kernels.json) time direct NumPy, prepared NumPy and the prepared metric in isolation. Hand-written NumPy can reuse the same arithmetic. Compare it with the metric to measure overhead. For a system speed comparison, give both implementations the same artifact, numerical policy, independent executions, durable records, authenticated reload and visualization. Charge initialization once per session and vary the request count.

## Reproduce

Follow the [locked project setup](https://github.com/pvd232/bami/blob/a51f6b4b515120e99f3c52d92af90fcad6b96411/README.md#verified-center-comparison). Set `PLATFORMS` to this evidence directory and run from the BAMI source root in the activated environment. Use a fresh output directory per configuration.

```bash
export VIPER_CHECKER="$PWD/.venv/bin/viper-probe"
export APPROVED_CHECKER_SHA256="$(python -c 'from bami.diagnostics.checker import checker_pin; print(checker_pin().sha256)')"
export OUT="$(mktemp -d)"
export PYTHONPATH="$PWD/src:$PLATFORMS/../sessions"
for trial in 1 2 3 4; do
    python "$PLATFORMS/../sessions/bench.py" resident 32 >> "$OUT/sessions.jsonl"
done
python "$PLATFORMS/warm_profile.py" resident 32 > "$OUT/profile.jsonl"
python "$PLATFORMS/reduction.py" > "$OUT/reduction.jsonl"
```

For the Linux controls, repeat three times per setting with the default command, with `OUT` under `/dev/shm`, and with `taskset -c 0` before Python using ordinary storage. The reduction hashes represent the ordered big-endian binary64 words. The original score hashes in each reduction log match the corresponding measured observations.
