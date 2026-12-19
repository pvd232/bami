# Split-half consensus recovery

See the [VIPER experiment journal](../../experiments/consensus_recovery/JOURNAL.md) for the four measurements, the breakdown of shared centers and a worked example of “other”.

## Findings

The two halves recovered similar weights for matched programs, while the number of retained centers varied from 12 to 24. The mean of the split-wise matched cosines was **0.9009**. Giving unmatched centers zero weight in the numerator and counting them in the denominator gave **0.8046** mean recovery (median 0.8120, range 0.6119–0.9161). Just 60 of 462 splits retained the same number of centers. Across the panel, 970 of 16,892 centers lacked a match, and 5,161 of 7,961 assigned pairs were mutual nearest neighbors.

| Original pair | Aligned | Shared nearest center | Exchanged | Other |
| --- | ---: | ---: | ---: | ---: |
| 7/21 | 71 | 357 | 0 | 34 |
| 13/15 | 13 | 391 | 3 | 55 |
| 19/20 | 98 | 1 | 0 | 363 |

The first two pairs often map to one center in at least one half. The comparison pair nearly always maps to distinct centers, but those centers align with both named counterparts in only 98 splits. Treat the 19 original identities as provisional. A shared nearest center could reflect a missing program or low resolution in a six-restart fit. This analysis alone gives insufficient grounds to merge programs.

VIPER run `01MA6FDXBCJQVDNTKXNDSXEBKK` completed in 7 minutes 2 seconds including publication. The L4 run and CPU replay agreed on every recorded partition field including 154,278 cosine values. The paper receipt binds nine scalar results across three experiments. The 15 targeted tests passed.

## What this tests

The previous comparison assigned candidates to consensus clusters using all 12 restarts. Here each half learns its own labels. The archived fit from run `01M9T4BSFRVMK5YZMV0935DDT6` supplies 360 normalized binary32 candidates across 2,000 genes. Each of the 924 six-restart subsets occurs once in 462 unordered complementary pairs. The original fit, input cells and stopping rule remain shared. The distribution describes sensitivity to the partition, with extensive overlap between partitions.

Each half retains every center represented in at least five of six restarts after clustering its 180 candidates. Both use the same Euclidean K-means implementation, 30 centers, ten starts, seed 0, tolerance 0.0001 and 300 iterations per start. The use of a fixed seed isolates sensitivity to membership for this particular clustering procedure.

## What the code checks

- `build_matches` reads the pinned fit. This build uses VIPER's standard unrestricted build permissions for native thread-pool discovery. It runs the existing CPU clustering routine. The NVIDIA L4 computes float64 cosine proposals, and SciPy chooses an assignment.
- For every cross-half center pair the verifier decodes the stored binary32 coordinates into integers. It computes inclusive rational cosine bounds and rounds each score only when the endpoint roundings agree. It gives matched edges their lower bounds and every alternative its upper bound. Equal feasible primal and dual objectives on this adverse matrix certify that the proposed matching remains optimal across the bounds. Positive and negative tests compare this check with exhaustive search on small rectangular matrices.
- Each split's sum of matched cosine values is divided by the larger number of retained centers for recovery or the smaller number for matched cosine. Both values round once to binary64. Each split gets equal weight. Counts of unmatched centers and mutual nearest neighbors pool all halves, and each margin is the difference of the two leading binary64 cosines in the opposite half.
- `measure_recovery` is a declared-input diagnostic. It resolves the original partition count through the `matches` input. VIPER verifies the count subtraction and the two means and equal-count ratio using Lean-backed rational specifications. The means take the exact sums of the binary64 split scores as input. The sums, clustering and assignments are checked by reproducing the panel separately. The Lean claims cover the scalar arithmetic on supplied inputs.
- CPU replay repeats the same clustering, arithmetic and matching implementation using CPU proposals. Agreement is a device consistency check. The independent optimality check is the dual calculation. The receipt binds the additional descriptive LaTeX file by its source digest.

## How to read the evidence

`partitions.jsonl.gz` contains the complete canonical CPU replay checked against the GPU run. Each JSON line contains both restart subsets, local candidate labels, retained cluster IDs, center digests, the binary64 cosine matrix, the selected row and column indices, scores and directional margins. Restart indices are zero-based. Labels are local to a half. The reference arrays give the nearest center row in each half for original programs 7, 21, 13, 15, 19 and 20, in that order. These references enter after the matching.

Aligned means that each reference maps across the chosen assignment to its own distinct nearest center. Shared center means both references have the same nearest center in at least one half. Exchanged means both correspondences are reversed. Other includes cases where a nearest center is unmatched or matched elsewhere. These are descriptive assignments without a similarity cutoff.

## Reproduction

Use the BAMI environment with its pinned VIPER checkout, Lean toolchain and inputs, the VIPER records for the cited runs, and TeX Live with latexmk and Poppler. The compressed evidence can be read independently of the private fit. Recomputing the clusterings requires the pinned fit. From the BAMI root, use the following environment for the GPU run.

```bash
source .venv/bin/activate
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export CUBLAS_WORKSPACE_CONFIG=:4096:8
python -m scripts.control_recovery
```

To verify the attached paper with a fresh CPU replay, use the archived ID below. To generate a fresh paper from a new successful run, replace that ID with the one printed by the GPU command and omit `--check`.

```bash
python -u -m scripts.verify_restart_similarity --run 01MA5BMMX54TYC7QWYDHX6JW5S --coverage-run 01MA5BPWJE4D9H7H5GM9SKDDR4 --recovery-run 01MA6FDXBCJQVDNTKXNDSXEBKK --check
```
