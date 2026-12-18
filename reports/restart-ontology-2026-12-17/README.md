# Restart separation, 17 December 2026

Of 1,978 eligible comparisons, **1,937 favored the original assignment** and **41 favored the swap** (2.0728%). There were no exact ties. The overall mean gap was 0.1407955254696955. A positive gap means that programs matched across restarts scored higher on average than programs swapped across restarts.

## Reproduction

This run starts from the pinned saved fit and the frozen comparison inventory. It covers all 360 restart candidates and 2,000 coordinates per candidate. It does not retrain the upstream factorization. Computation ran on a local Apple silicon CPU using [VIPER d9e088dd](https://github.com/pvd232/viper/commit/d9e088dd5170010952e83bcb57997f58d2a0be56).

The Python worker ran VIPER's packed dot products. A separate Lean executable read the source binary32 words and labels, reconstructed the groups and calculated the seven rational fields. They agreed at all **13,846** positions. The archived packed evidence also matched every exact field, sign, stable rank, and the membership, count, tie count, sum and centered sum of squares for all 64 groups. These groups comprise the overall panel, 51 program pairs and 12 leave-one-restart-out analyses.

The files below were regenerated from the saved graph and compared byte for byte to the independent originals. Fresh runs mint distinct producer IDs. Compare the numerical streams across runs and preserve the [receipt.json](https://github.com/pvd232/bami/blob/0572f45c76d34c33f56eb2c2466f635b869253cd/reports/restart-ontology-2026-12-17/receipt.json) of each graph separately.

| Output | SHA-256 |
| --- | --- |
| Ordered keys, source indices, rationals, binary64 words, signs and rounded subtraction | `46a659d3e09619824778f191056d1a5687266088ec81c833dd0ec2b2593e46ef` |
| Ordered keys, binary64 words and signs, matching both archived workers | `31f50f8532d72f2368e58f8eb6e6d7045067d87ba211cdbe9ac192b22964c970` |
| Packed comparison baseline | `ada15cd2168ba6dcfa339f92ce578f5bb619a6688d7bc91d862d70792cf4cf99` |

## Reproduction from generated declarations

The lockfile now selects [VIPER 1d0c968f](https://github.com/pvd232/viper/commit/1d0c968f3db89ba44045f467ab181265996273a1). This revision supports histories containing a mixture of independently published results and inline observations. The original [receipt.json](https://github.com/pvd232/bami/blob/0572f45c76d34c33f56eb2c2466f635b869253cd/reports/restart-ontology-2026-12-17/receipt.json) above retains its original producer and is replayable under this pin.

A second execution from the same saved fit used a separate installation of the [generated wheel](https://storage.cloud.google.com/bami-viper-495543090294/ontology/viper/1d0c968f3db89ba44045f467ab181265996273a1/62079a7d97a48b4b4fc7b4b9d36266555bdde09a9da6f1e075c0f219ad727264/viper_provenance-0.7.6b5-py3-none-any.whl). Its SHA-256 is `62079a7d97a48b4b4fc7b4b9d36266555bdde09a9da6f1e075c0f219ad727264`. Both numerical files matched the original bytes. Only the execution, verification, diagnostic and report references changed in [wheel-receipt.json](https://github.com/pvd232/bami/blob/0572f45c76d34c33f56eb2c2466f635b869253cd/reports/restart-ontology-2026-12-17/wheel-receipt.json). The original cloud archive corresponds to the first receipt. Keep each receipt with its own registry.

Run `python tools/generate_library.py --verify-history --wheel dist` in the [VIPER branch](https://github.com/pvd232/viper/tree/refactor/lean-ontology) to check the historical declarations and build from Lean. The wheel includes host code for validation, dispatch and numerical kernels. Running `python -m pytest -q` with the saved fit, historical checker, comparison panel and report available passed all 93 tests under both the source pin and the generated wheel.

## Earlier NumPy calculation

The historical CSV rounded intermediate calculations. The portable calculation evaluates exact rational expressions, then rounds each final field once. **12,407 of 13,846** words differ from that CSV. Every comparison kept its sign. Subtracting the displayed means can differ from rounding the exact gap. The reference file retains both quantities.

| Field | Changed words | Maximum absolute difference | Programs A, B and restarts R, S |
| --- | ---: | ---: | --- |
| `a_r_a_s` | 1,659 | 3.33066907e-15 | 8, 20, 3, 12 |
| `a_r_b_s` | 1,876 | 3.88578059e-15 | 7, 21, 1, 2 |
| `b_r_a_s` | 1,887 | 3.44169138e-15 | 13, 19, 3, 6 |
| `b_r_b_s` | 1,642 | 3.77475828e-15 | 19, 27, 1, 12 |
| `same` | 1,555 | 2.55351296e-15 | 20, 27, 1, 12 |
| `same_minus_swapped` | 1,956 | 3.55271368e-15 | 8, 13, 2, 11 |
| `swapped` | 1,832 | 2.10942375e-15 | 7, 19, 1, 6 |

The comparison between programs 13 and 15 at restarts 5 and 6 has gap word `13814803572061720872`. Follow the measurement citation in `report.json` to its ordered operands. Each of the four views cites its generating diagnostic.

## Replay

The [cloud archive](https://storage.cloud.google.com/bami-viper-495543090294/ontology/reports/379f46dd413b0557ef99aa6a8b026e063c8be69d465513cd6e1b96bc94f1828d/restart-report.zip) includes the registry, receipt, report and both ordered data streams. Its SHA-256 is `4c80d0e586c3653509fe30de6b96e12e679621ee6055a0538dd511a1ea715cc1`. The downloaded archive was compared byte for byte and all four derived files were rebuilt using only its registry and receipt.

With the locked project environment active, extract the archive into `results` and run `python scripts/restart_report.py results --replay`. Open `results/report.html` and follow its link to the numerical record. For a new run build the Lean targets in `lean`, then use `python scripts/restart_report.py fresh --inputs "$BAMI_PORTABLE_INPUTS" --archive "$ORIGINAL"` and `python scripts/restart_report.py fresh --replay`. The [restart-inputs.zip](https://storage.cloud.google.com/bami-viper-495543090294/ontology/inputs/b13bebadbd0151ab0fd6c5b6a31a2d50addb9a8a4c2706315d194f757cbc7b02/restart-inputs.zip) archive has SHA-256 `b13bebadbd0151ab0fd6c5b6a31a2d50addb9a8a4c2706315d194f757cbc7b02`. Extract it into an empty folder. Set `BAMI_PORTABLE_INPUTS` to the extracted `inputs` directory and `ORIGINAL` to the adjacent `diagnostics.bin`. The separate input archive contains the saved fit, producer metadata, both CSVs and the pinned packed baseline.

A clean installation of the wheel built from the generated source distribution reproduced both streams byte for byte using only these downloaded inputs and the locked tools. The package contents matched the directly generated wheel in all 149 files.
