# Linux warm requests by CPU placement

Separating the workers on one AMD EPYC 7B12 VM reduced the median warm sweep from **28.94 to 25.61 ms**, an 11.5% reduction. Separate cores won five of six paired trials. The [earlier Mac target](../platforms/README.md) remains 13.50 ms. The earlier Linux VM ran on a different Xeon processor. Its 35.97 ms result combines several changes and cannot isolate affinity.

## Controlled measurements

Each of six trials per placement ran 32 successive 171-pair sweeps under the original bitwise policy. The [driver](../sessions/bench.py) verifies every binding, original ordinal, fresh owner, execution identity and local NumPy word after the timed steps. Timings include two actual executions, publication, authenticated reload and rendering in memory. The first request initializes the workers and sets affinity. Report the median of steps 2–32 for each session and the median over those six sessions. Components have separate medians.

| [Placement](requests.jsonl) | Execution and publication | Reload | SVG | Warm total |
|---|---:|---:|---:|---:|
| Parent shares a core with both workers | 19.05 | 6.40 | 2.41 | 28.39 ms |
| Parent isolated, workers on sibling threads | 19.32 | 6.09 | 2.38 | 28.94 ms |
| Parent isolated, workers on separate cores | 16.76 | 5.99 | 2.41 | 25.61 ms |
| Scheduler chooses all CPUs | 17.45 | 6.03 | 2.36 | 26.37 ms |

Use the [guest topology](topology.txt) and [affinity driver](affinity.py) for the distinction. CPUs 0 and 4 represent siblings and CPUs 0 and 1 represent distinct cores. The guest exposes four cores with two threads each. The primary comparison holds the parent on CPU 2. We alternated test order and worker assignments. Linux CPU affinity constrains guest scheduling. Host scheduling and other tenants remain uncontrolled. Separate-core trials ranged from 22.94 to 37.26 ms.

## Worker breakdown

Three additional [instrumented sessions](trace_workers.py) per setting separated the intervals below. Parent measurements include time waiting for both children. Per-worker times use the median of the six worker medians. Nested intervals overlap.

| [Interval](traces.jsonl) | Sibling threads | Separate cores |
|---|---:|---:|
| Parent dispatch through decoded replies | 9.73 ms | 7.51 ms |
| Worker authorization and runtime check | 2.28 ms | 1.66 ms |
| Worker scoring including observation construction | 3.15 ms | 2.01 ms |
| Metric invocation within scoring | 1.16 ms | 0.65 ms |
| Encode one worker reply | 0.34 ms | 0.22 ms |
| Decode one reply in the parent | 0.94 ms | 1.03 ms |

The metric invocation is a small fraction of the full path. The next useful targets are repeated evidence encoding, validation and reconstruction of the same 171 fields. Preserve fresh ownership, independent executions and exact reload checks.

## Plan encoding control

A [second experiment](digest_trial.py) held workers on separate cores. Six alternating sessions per variant measured 24.66 ms for the unmodified copy and 22.54 ms with a single saved plan digest. Each candidate regenerated the Pydantic JSON string and reused the canonical digest only when that string matched. This won five of six trials. The trial estimates the cost of repeated canonicalization. Shipping it requires proving that equality of the comparison key preserves the full canonical representation and limiting retention to a single session. The installed package remains unchanged.

## Reproduction

Use the [locked setup](../platforms/README.md#reproduce) on Linux. Put the [original driver](../sessions/bench.py) beside the three Python scripts in a temporary directory. Set the original run, checker, approved SHA-256, unique output directory and single-threaded BLAS variables. Run from the BAMI source root in the activated environment. Here `D` denotes the temporary directory.

```bash
for trial in 0 1 2 3 4 5; do
    order="compact shared separate free"
    if (( trial % 2 )); then order="free separate shared compact"; fi
    for mode in $order; do
        python "$D/affinity.py" "$mode" "$trial"
    done
done
for trial in 0 1 2; do
    for cpus in 0,4 0,1; do
        VIPER_CPUS="$cpus" taskset -c 2 python "$D/trace_workers.py" resident 32
    done
done
copies="$(mktemp -d)"
python "$D/digest_trial.py" "$copies"
for trial in 0 1 2 3 4 5; do
    order="baseline memo"
    if (( trial % 2 )); then order="memo baseline"; fi
    for tag in $order; do
        PYTHONPATH="$copies/$tag" python "$D/affinity.py" separate "$trial"
    done
done
```

The [portable numerical pilot](../portable/README.md) is a separate experiment. Its performance uses the default scheduler and its measurement includes the numerical gate before rendering.
