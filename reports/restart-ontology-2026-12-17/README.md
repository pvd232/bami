# Restart separation, 17 December 2026

Of 1,978 eligible comparisons, **1,937 favored the original assignment** and **41 favored the swap** (2.0728%). There were no exact ties. The overall mean gap was 0.1407955254696955. A positive gap means that programs matched across restarts scored higher on average than programs swapped across restarts.

## Reproduction

This run starts from the pinned saved fit and the frozen comparison inventory. It covers all 360 restart candidates and 2,000 coordinates per candidate. It does not retrain the upstream factorization. Computation ran on a local Apple silicon CPU using [VIPER d9e088dd](https://github.com/pvd232/viper/commit/d9e088dd5170010952e83bcb57997f58d2a0be56).

The Python worker ran VIPER's packed dot products. A separate Lean executable read the source binary32 words and labels, reconstructed the groups and calculated the seven rational fields. They agreed at all **13,846** positions. The archived packed evidence also matched every exact field, sign, stable rank, and the membership, count, tie count, sum and centered sum of squares for all 64 groups. These groups comprise the overall panel, 51 program pairs and 12 leave-one-restart-out analyses.

The files below were regenerated from the saved graph and compared byte for byte to the independent originals. Fresh runs mint distinct producer IDs. Compare the numerical streams across runs and preserve the [receipt.json](receipt.json) of each graph separately.

| Output | SHA-256 |
| --- | --- |
| Ordered keys, source indices, rationals, binary64 words, signs and rounded subtraction | `46a659d3e09619824778f191056d1a5687266088ec81c833dd0ec2b2593e46ef` |
| Ordered keys, binary64 words and signs, matching both archived workers | `31f50f8532d72f2368e58f8eb6e6d7045067d87ba211cdbe9ac192b22964c970` |
| Packed comparison baseline | `ada15cd2168ba6dcfa339f92ce578f5bb619a6688d7bc91d862d70792cf4cf99` |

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

With the locked project environment active, extract the archive into `results` and run `python scripts/restart_report.py results --replay`. Open `results/report.html` and follow its link to the numerical record. For a new run build the Lean targets in `lean`, then use `python scripts/restart_report.py fresh --inputs "$BAMI_PORTABLE_INPUTS" --archive "$ORIGINAL"` and `python scripts/restart_report.py fresh --replay`. The input directory contains the saved fit, its metadata archive and the two original CSVs. The archive argument selects the pinned `diagnostics.bin`. The report archive omits the input dataset.
