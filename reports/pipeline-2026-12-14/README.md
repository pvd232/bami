# BAMI pipeline performance on December 14, 2026

**The revised command took 7m 55s, down from 12m 10s on the same L4.** The normalized H5AD shrank from 10.68 to 1.84 GB (82.8% smaller). The decoded matrix, fitted programs and diagnostic scores were identical.

Row compression was an experiment. BAMI has since returned to the original HDF5 layout. The timings below describe the measured revisions.

## Where time went

Each column represents one complete execution with the same ten stages and seed 9. The first run was in Taiwan. The two Virginia runs used fresh checkouts, the same four-vCPU G2 worker, driver, NVIDIA L4 and US storage bucket. Both Virginia runs downloaded the inputs and used VIPER [0739cfb](https://github.com/pvd232/viper/commit/0739cfb7bfaa1cb184019c2cdbfd50028506eebf). The only production change between them was [how BAMI stores the normalized matrix](https://github.com/pvd232/bami/commit/ba4395b6d4e7d010f7ee05dca61b3699b45e0224).

| Measure | Original · Taiwan | Current VIPER · Virginia | Row compression · Virginia |
| --- | ---: | ---: | ---: |
| K562 acquisition, checks and snapshot | 938.5 s | 110.0 s | 95.7 s |
| Normalization and snapshot | 249.0 s | 117.8 s | 130.3 s |
| Both control preparation stages | 162.1 s | 158.7 s | 66.6 s |
| Fit | 32.4 s | 32.2 s | 31.4 s |
| Allocation in VIPER to last stage and run checks | 24m 55s | 8m 58s | 6m 48s |
| Additional time to verified publication | 31m 12s | 2m 58s | 0m 50s |
| **VIPER allocation to verified publication** | 56m 07s | 11m 57s | 7m 38s |
| Full command including imports and exit | — | 12m 10s | 7m 55s |
| Normalized H5AD on disk | 10.68 GB | 10.68 GB | 1.84 GB |

The first run lacks process-launch telemetry. For a consistent comparison, the bold row starts at the first VIPER journal entry and ends at the publication record's successful write, with one-second precision for the archived records. It excludes VM provisioning, imports and later cache cleanup. Cloud work overlaps stages. The publication row counts only the wait after VIPER marked the run successful. See the [complete timing table](comparison.csv).

Of the 254.7 seconds saved, 213.2 seconds came between the start of normalization and verified publication. That interval fell from 538.3 to 325.1 seconds. The rest includes a 45.8-second head start in earlier stages, partly offset by longer startup and exit. Page cache, concurrent publication, upstream transfer rates and run order can affect these timings. The earlier Taiwan comparison also includes region, worker provisioning and VIPER changes. These single runs give observed timings, with limited evidence for attributing the entire difference to one change.

## Why the layout matters

The previous HDF5 chunks covered 1,212 cells and 67 genes each. Both control stages select 10,462 scattered cells, so reading those rows can touch most chunks twice. The new layout uses one 8,563-gene row per chunk with standard lossless gzip at level 1. It retains the full atlas and lets each stage decompress just the cells it selects. The [8,192-row sample](baseline/sample.json) compares candidate encodings in memory. Automatic chunk sizes depend on the matrix shape.

Normalization took 12.5 seconds longer. The two control stages together went from 158.7 to 66.6 seconds. Whole-worker disk reads during them fell from 20.98 to 1.17 GB. Across the full command, network receive traffic changed from 34.18 to 25.08 GB, and sends from 22.23 to 13.35 GB.

## What stayed the same

The first Virginia run reproduced the ten original artifact hashes. In the second, only the H5AD container changed. Both yielded the same SHA-256 over all 310,156 × 8,563 decoded float32 values in row order, `850f9e570e93069cc2337e291114befa7e94b604eae6d3c50809d03e9dd67c97`. Both installations used PyTorch 2.15.0+cu132. VIPER completed 23 snapshots in each run. A separate check matched the version pointers against the generations of all 81 snapshot members per run and downloaded the fitted NPZ and diagnostic CSV with generation preconditions. Both files matched the original bytes, preserving the [19 programs and 4.66% in-sample reconstruction improvement](../control-programs-2026-12-14/README.md).

| Evidence | First Virginia run | Row compression |
| --- | --- | --- |
| Run | [44428c0](../../experiments/bami_preparation/runs/baseline/01M9THVA5XYGXA8BFX7FT8ME6A/resolved.yaml) | [ba4395b](../../experiments/bami_preparation/runs/baseline/01M9TJMCVBG8K0FAWF0AAE3MRC/resolved.yaml) |
| Resources | [Stage measurements](baseline/phases.csv) | [Stage measurements](layout/phases.csv) |
| Checks | [Output hashes](baseline/verified.json) · [Matrix](baseline/atlas.json) | [Output hashes](layout/verified.json) · [Matrix](layout/atlas.json) |

## Resource use with row compression

| Phase | s | CPU % | GPU % | Peak RAM GB | Read GB | Write GB | In GB | Out GB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| startup | 16.1 | 39.7 | 0.1 | 2.17 | 2.614 | 0.016 | 0.000 | 0.000 |
| download k562 | 95.7 | 14.8 | 0.0 | 2.28 | 0.186 | 10.771 | 10.746 | 0.010 |
| download gears k562 | 7.5 | 36.8 | 0.0 | 2.29 | 0.000 | 0.670 | 0.694 | 0.001 |
| select cells | 28.7 | 46.7 | 0.0 | 3.02 | 0.024 | 0.016 | 0.008 | 0.405 |
| normalize atlas | 130.3 | 28.9 | 0.0 | 3.25 | 0.998 | 1.849 | 0.185 | 9.607 |
| select control genes | 14.2 | 34.0 | 0.0 | 4.90 | 0.189 | 0.044 | 0.522 | 0.680 |
| select response genes | 27.9 | 52.5 | 0.0 | 2.95 | 0.888 | 1.595 | 3.002 | 0.010 |
| prepare control expression | 38.8 | 51.0 | 0.0 | 3.23 | 1.171 | 0.070 | 4.275 | 0.009 |
| prepare control nuisance | 27.7 | 53.0 | 0.0 | 3.02 | 0.002 | 0.023 | 2.986 | 0.005 |
| fit control programs | 31.4 | 42.8 | 24.0 | 4.27 | 1.318 | 0.013 | 0.695 | 1.005 |
| inspect control programs | 4.7 | 29.2 | 0.0 | 3.21 | 0.001 | 0.009 | 0.005 | 0.368 |
| publication wait | 52.3 | 15.9 | 0.0 | 2.98 | 0.276 | 0.055 | 1.967 | 1.252 |
| total | 475.4 | 31.9 | 1.6 | 4.90 | 7.667 | 15.131 | 25.084 | 13.351 |

CPU measures busy time across four vCPUs and excludes idle and I/O wait. RAM uses total minus available. Linux host counters were sampled each second and split proportionally at journal boundaries. Disk and network deltas include overlapping background activity. A zero rounded to three decimals can include a small transfer. The raw process read counters include cached reads and can include reaped children. Treat those counters separately, since summing parent and child values double counts work. GPU percentages are averages of NVIDIA utilization samples every 500 ms. CSV files also give GPU memory peaks, CPU I/O wait and timing from snapshot start to the next stage. Units are decimal GB and MB, with GPU memory in MiB.

The BAMI suite passed 16 tests on the Mac and 18 on the L4, including CUDA cases. The GPU tests and matrix check ran after the measured command exited.

## Remaining costs

The L4 stayed allocated throughout, averaging 1.60% sampled utilization. Fitting reached 100% and took 31.4 seconds. Splitting the GPU fit from CPU preparation could reduce paid GPU time. A split would add its own provisioning and artifact transfer costs. Cloud verification still reads uploaded bytes back to validate SHA-256. Local cleanup continued for about 106 seconds after the first command and 50 seconds after the second. The first cleanup overlapped the first 18 seconds of the second launch. The resource table includes that overlap.

## Reproduce the measurements

Use a clean checkout of the selected revision on a Linux CUDA worker with the locked environment, aria2 and the configured bucket. Keep the scripts outside the measured checkout if the revision predates this report. Run the observer from the repository root. Set `BENCH` to the absolute directory containing these measurement scripts. Use a new output path for every execution.

```sh
OUT="$HOME/bami-measurement"
.venv/bin/python "$BENCH/observe.py" "$OUT" &
driver=$!
while [ ! -s "$OUT/meta.json" ] && kill -0 "$driver" 2>/dev/null; do sleep 1; done
.venv/bin/python "$BENCH/atlas_check.py" "$OUT" &
check=$!
wait "$driver" && wait "$check" && .venv/bin/python "$BENCH/summarize.py" "$OUT"
```

The atlas checker holds an open, read-only file descriptor before cleanup. It reads the data after the command exits. Pass `--trial` to include the in-memory sample comparison. To regenerate the phase tables from these archived measurements, run `python summarize.py baseline` and `python summarize.py layout` here. The archived journals retain event times and stage IDs. The archived metadata omits the worker name and process ID.
