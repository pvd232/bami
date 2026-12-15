# Diagnostic startup and reuse

The saved-fit driver measured a full sweep of 171 pairs on two independent workers, with a fresh owner and two execution IDs for each sweep. Timings include shutdown, publication, authenticated reload and in-memory SVG rendering. Plan creation, reference arithmetic and disk export of the SVG are excluded.

| Total time, four paired trials | #57 | #60 | Speedup |
|---|---:|---:|---:|
| One request | 2.34 s | 0.90 s | 2.59× |
| Eight requests, one at a time | 15.07 s | 1.16 s | 12.96× |
| One group of 32 | 3.01 s | 1.68 s | 1.79× |

#57 launches both workers for each successive request. #60 keeps them inside `diagnostics.session(reuse_workers=True)`. Both versions use `execute_many` for the group of 32. All **112,176** binary64 scores in these paired trials agreed with the direct NumPy reference. Saving startup cost does not accelerate NumPy itself.

In six further paired trials against #58, one fresh request fell from **1,807 ms to 990 ms**. In four sessions of 32 sequential requests, the median warm sweep took **39.05 ms** excluding the first request and teardown.

## Separating costs

The [direct samples](direct.jsonl) alternate which revision runs first. The table reports median total time per workload and divides medians. The [session benchmark](../sessions/README.md) defines the driver, source artifact, controls and raw step fields. The [warm samples](warm.jsonl) use the median of the four medians over steps 2 through 32. The [profile](final-phases.jsonl) ran separately. Imports took 540.43 ms per worker, compared with 610.39 ms on #58 and 1060.84 ms on #57. Worker imports overlap.

| Median on the same two-vCPU Linux VM | Previous | Compact |
|---|---:|---:|
| Executable bytes | 136,289,416 | 5,660,712 |
| Authenticate checker | 426.63 ms | 18.57 ms |
| Launch, compare one triple and exit | 72.29 ms | 6.09 ms |
| One fresh request, #58 Python on both sides | 1,755.41 ms | 1,102.63 ms |
| One fresh request, #58 vs #60 | 1,806.51 ms | 990.26 ms |
| Eight successive requests, #58 vs #60 | 2,101.79 ms | 1,303.81 ms |

[Authentication and launch](slim.json) used eight alternating trials. [Checker only](cold.jsonl) and [combined](final.jsonl) used six alternating trials each. The previous executable came from the unchanged #57 checker. Both #58 and #60 use unreleased 0.7.6b4 metadata with a separately pinned executable. Across the three full-path comparisons here and the additional warm runs, 229,824 scores matched the direct reference bit for bit. The [arithmetic control](../sessions/kernels.json) remains much cheaper than an audited sweep.

## Correctness boundary

[The reader](https://github.com/pvd232/viper/blob/0fe4dd9900a65b3a29de1b44f787497fcb521ffe/lean/Wire.lean) accepts one complete value on each text channel. Removing compiler imports keeps the runtime small using the normal Lake build. Merely narrowing the compiler JSON import or stripping debug sections had no material effect. [The packed proofs](https://github.com/pvd232/viper/blob/0fe4dd9900a65b3a29de1b44f787497fcb521ffe/lean/Probe.lean) still check the same bytes and assignment relation. The text parser itself is a tested premise. Replaying 22 Lean modules on both macOS and Linux also regenerated the Python observation schema byte for byte.

[206 differential frames](comparisons.py) matched their independent expected outcomes with both executables. [96 were accepted and 110 rejected](differential.json). The [Unicode test](unicode_all.py) encoded every scalar in escaped and UTF-8 form in 68 blocks. All [1,112,064 scalars matched, and changing the last scalar in each block produced 68 rejections](unicode.json). The final [runtime checks](https://github.com/pvd232/viper/blob/0fe4dd9900a65b3a29de1b44f787497fcb521ffe/tests/test_bound_measurement.py) include edited signature and source bytes. 313 focused tests on macOS and 67 BAMI consumer tests on Linux passed with the [same test fixture adjustment](../batches/consumer-test.patch) as the earlier trials.

Full reports under bitwise, absolute and attribution policies each retained every ordinal, field, binding, score and SVG label from the original fit. The table lists digests of the authenticated observation files from those additional runs.

| Policy | Run | SHA-256 |
|---|---|---|
| bitwise | `01M9X76199WJNB9C5PAJBJEJW9` | `129cab6bb03a8e429e05e35410a4e5832c59ee5ac6fd9cbad10a09a756c63382` |
| absolute | `01M9X7647DSW4Z1SCEMWJ4FPAM` | `e6cc73214eb537692778a54bb76ab4c7cf2927ac18a2cdcd0c455f7a918beaf0` |
| attribution | `01M9X7678XSJFMNEK5W5620SV9` | `c25d8c045768d2b3ee08e9cd0b7584db2b36bda75252e16ec0cbe0a68f64095d` |

## Reproduction

Use the [same environment and driver](../sessions/README.md#reproduction) and new output directories for each run. Keep the #57 source tree as `base`, the [#58 source](https://github.com/pvd232/viper/commit/2f40617b45e3b9fd55cefc725425bc6d5c43b10c) as `candidate` and [#60](https://github.com/pvd232/viper/commit/0fe4dd9900a65b3a29de1b44f787497fcb521ffe) as `final`. Build all three with the pinned Lean toolchain. Use each matching version of the Python package and this directory as `STARTUP`.

| Linux build | SHA-256 measured on this VM |
|---|---|
| #57 and #58 | `bf4c9eb0d34bf1444e12846d76e43f8b0e6f59e4509850d174687f81c2b9c10b` |
| #60 candidate for review | `fd56a09be5601e98369c48fcc3be42be1f280e2b64cf1d24640f785bef972e86` |

Run the ordinary Lake build without changing linker flags. Compare the result with the corresponding reviewed digest before running an experiment. A digest from a different build requires its own review.

```bash
set -eu
export OUT="$(mktemp -d)" BAMI_SAVED_RUN="$D/run"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
for tag in base candidate final; do
    uv pip install --no-deps --target "$OUT/lib-$tag" "$D/$tag"
    (cd "$D/$tag/lean" && lake build probe CertifiedEntry Occurrence Batch StageProvenance MetricAddress)
done
cd "$BAMI"
for trial in 0 1 2 3; do
    if ((trial % 2)); then order="base final"; else order="final base"; fi
    for tag in $order; do
        export PYTHONPATH="$D/$tag/src:$OUT/lib-$tag:$BAMI/src"
        export VIPER_CHECKER="$D/$tag/lean/.lake/build/bin/probe"
        export APPROVED_CHECKER_SHA256=bf4c9eb0d34bf1444e12846d76e43f8b0e6f59e4509850d174687f81c2b9c10b
        mode=fresh
        if [ "$tag" = final ]; then
            export APPROVED_CHECKER_SHA256=fd56a09be5601e98369c48fcc3be42be1f280e2b64cf1d24640f785bef972e86
            mode=resident
        fi
        echo "$APPROVED_CHECKER_SHA256  $VIPER_CHECKER" | sha256sum -c -
        python "$STARTUP/../sessions/bench.py" fresh 1 >> "$OUT/direct.jsonl"
        python "$STARTUP/../sessions/bench.py" "$mode" 8 >> "$OUT/direct.jsonl"
        python "$STARTUP/../sessions/bench.py" batch 32 >> "$OUT/direct.jsonl"
    done
done
python "$STARTUP/unicode_all.py"
COMPACT="$VIPER_CHECKER" VIPER_CHECKER="$D/base/lean/.lake/build/bin/probe" python "$STARTUP/comparisons.py"
```

For the paired #58 comparisons, use `candidate` in place of `base`, choose `resident` for both eight-request runs and omit the batch. The checker-only trials keep `candidate` Python with both executables. Run six trials of each comparison. To reproduce the warm series run `bench.py resident 32` four times with the final configuration. For the launch microbenchmark use [the timing loop](timing.py) with `VIPER_CHECKER` set to the baseline executable and `COMPACT` to the smaller executable.
