# CNMF-04 · Does a single density cutoff transfer across representations?

## Inputs and provenance

Run ID: `01MAB5RDHV33PFW6P1R80HPSNY`

VIPER `6dcf6e96` ran on Work 2 with one L4. BAMI used `7fee7a6` for the count banks, `afd19c5` for consensus and `fa9fa94` for scoring. All model inputs trace to the same ordered 8,369 training controls and 2,000 selected genes. The preparation stage's train SHA-256 is `5c8629ac64841a0d4b91dbc2a4db5ba5d90c8896e9d7ebd52e18306699b70228`.

| Producer run | Stage | Artifact |
| --- | --- | --- |
| `01MAAXNYN03B5C2BVT5A5ZDE3E` | `prepare_cnmf_expression` | `train` |
| `01MAAZA3RS6VW04W77WC2Z6143` | `paired_fit` | `mean` |
| `01MAB4Z9Z86JHXMKFAR3M4MWMV` | `fit_nb10_full`, `fit_poisson_clip` | `candidates` from each |
| `01MAB58MHZFD0EYR5MKWMM6ZGT` | `screen_linear_double`, `screen_nb10_full`, `screen_poisson_clip` | `fits` from each |
| `01MA7AFZMWRN2XCRRJFTGAY93B` | `reconstruct_dixit_gene_states` | `state_signatures` (11 states) |
| `01MA7AD38XZQHRKPRT6W1XTSP1` | `reconstruct_dixit_gene_states` | `state_signatures` (17 states) |

The following VIPER reference resolves the scoring run. Select stage `compare` and artifact `results` or `evidence`. The recovered `results` digest matched the local run.

```text
viper://pvd232/bami_fresh_20261214@b4d177163b2b4666576f06c70979b3148d74edabcb0567edd1b319e439dbf5ad/experiments/cnmf04_scores/runs/paired/01MAB5RDHV33PFW6P1R80HPSNY/resolved.yaml
```

## Methods

Each representation supplies 30 candidates from each of 12 restarts. [The count fits](banks.py) use seed 9. Linear Double reuses the [correctly rounded mean bank](../linear_double_invariance/JOURNAL.md). Each comparison holds that representation's candidate bank fixed.

[Consensus](consensus.py) compares all candidates, the densest 90%, and mean neighbor distance strictly below 0.7214. It uses three neighbors in the full bank and one within each half. The four paired partitions are indices 237, 313, 191 and 136 from the 462 distinct six-versus-six restarts with restart zero on the left. Each half independently recomputes distances, filtering and clustering. The first minimum exact inertia among ten K-means++ starts wins each fit. Coverage requires representation in at least nine full-bank restarts or five half-bank restarts.

[Scoring](measure.py) evaluates both all 30 clusters and the coverage-qualified subset. The main table uses the latter.

- Stability averages four one-to-one cosine matches between halves. Each split divides total matched cosine by the larger program count, assigning zero to unmatched programs.
- Separation is the mean advantage of matching like clusters over swapping their identities. Each eligible pair of clusters must occur in both restarts. Each comparison averages candidate cosines across the corresponding restart groups. The eligible comparisons can change with filtering.
- External correspondence matches programs one-to-one to Dixit K562 states using positive Spearman correlations over the 1,839 shared genes. Unmatched states receive zero. The denominator is the state count. The primary signature uses mean z differences at 11 states. The 17-state version and Welch t signatures provide sensitivity checks. Linear Double subtracts half the negative channel, NB10 subtracts the negative channel and Poisson Clip uses its single channel.

## Results

The [441 VIPER measurement records](../cnmf04_scores/runs/paired/01MAB5RDHV33PFW6P1R80HPSNY/attempts/1/measurements) include 396 mean endpoints, 18 mean coverage values, 18 positive separation fractions and nine retained counts. The positive fraction counts eligible comparisons whose separation exceeds zero.

### Programs meeting the coverage rule

| Representation | Rule | Candidates | Programs | Stability | Separation | Positive fraction | Dixit 11 | Dixit 17 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Linear Double | All | 360 | 23 | 0.78588 | 0.40791 | 0.99864 | 0.28101 | 0.25988 |
| Linear Double | Densest 90% | 324 | 18 | 0.74746 | 0.44406 | 0.99986 | 0.27522 | 0.22995 |
| Linear Double | Below 0.7214 | 337 | 23 | 0.76751 | 0.41407 | 0.99786 | 0.26753 | 0.26182 |
| NB10 | All | 360 | 25 | 0.92417 | 0.75364 | 1.00000 | 0.25506 | 0.23593 |
| NB10 | Densest 90% | 324 | 24 | 0.93654 | 0.78572 | 0.99994 | 0.25843 | 0.22574 |
| NB10 | Below 0.7214 | 357 | 26 | 0.93348 | 0.74500 | 0.99990 | 0.28662 | 0.24616 |
| Poisson Clip | All | 360 | 27 | 0.89402 | 0.83148 | 1.00000 | 0.25103 | 0.21133 |
| Poisson Clip | Densest 90% | 324 | 26 | 0.91850 | 0.86484 | 1.00000 | 0.25133 | 0.21305 |
| Poisson Clip | Below 0.7214 | 350 | 26 | 0.90683 | 0.84215 | 1.00000 | 0.25194 | 0.21314 |

### Paired stability by partition

| Representation | Rule | 237 | 313 | 191 | 136 |
| --- | --- | ---: | ---: | ---: | ---: |
| Linear Double | All | 0.83674 | 0.70814 | 0.81741 | 0.78125 |
| Linear Double | Densest 90% | 0.79180 | 0.68357 | 0.81663 | 0.69784 |
| Linear Double | Below 0.7214 | 0.80619 | 0.73355 | 0.77658 | 0.75370 |
| NB10 | All | 0.93291 | 0.93848 | 0.92022 | 0.90509 |
| NB10 | Densest 90% | 0.98163 | 0.92320 | 0.89569 | 0.94565 |
| NB10 | Below 0.7214 | 0.96873 | 0.93476 | 0.88192 | 0.94850 |
| Poisson Clip | All | 0.89499 | 0.92731 | 0.86798 | 0.88581 |
| Poisson Clip | Densest 90% | 0.91839 | 0.92464 | 0.91489 | 0.91608 |
| Poisson Clip | Below 0.7214 | 0.91848 | 0.92831 | 0.89542 | 0.88510 |

### All 30 clusters before applying coverage

| Representation | Rule | Stability | Separation | Positive fraction | Dixit 11 | Dixit 17 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Linear Double | All | 0.89101 | 0.40516 | 0.99833 | 0.28670 | 0.27780 |
| Linear Double | Densest 90% | 0.88330 | 0.43521 | 0.99912 | 0.28996 | 0.27944 |
| Linear Double | Below 0.7214 | 0.88998 | 0.41837 | 0.99780 | 0.29312 | 0.28985 |
| NB10 | All | 0.92935 | 0.74113 | 1.00000 | 0.25862 | 0.24911 |
| NB10 | Densest 90% | 0.93232 | 0.77582 | 0.99989 | 0.27993 | 0.25476 |
| NB10 | Below 0.7214 | 0.93625 | 0.74091 | 0.99986 | 0.28854 | 0.25906 |
| Poisson Clip | All | 0.94381 | 0.82303 | 1.00000 | 0.25288 | 0.21817 |
| Poisson Clip | Densest 90% | 0.94757 | 0.85707 | 1.00000 | 0.25375 | 0.22059 |
| Poisson Clip | Below 0.7214 | 0.95012 | 0.83859 | 1.00000 | 0.25596 | 0.22065 |

## Interpretation and decision

Keep production unchanged. The cutoff of 0.7214 removed 23 Linear Double candidates, three NB10 candidates and ten Poisson Clip candidates. A shared numerical cutoff produced different selection rates.

- Linear Double had its best qualified stability and 11-state match without filtering. Keeping the densest 90% increased separation but lowered stability in each of the four splits and reduced the qualified count from 23 to 18.
- NB10 had its best qualified stability with the densest 90%. The 0.7214 rule scored highest on the 11-state match and kept 26 programs. The two filters each won two splits against the other on stability.
- Poisson Clip had its best qualified stability and separation with the densest 90%. Its 11-state scores differed by less than 0.001 across rules.

The coverage rule affects the ranking. With all 30 clusters, NB10 and Poisson Clip both had their highest mean stability at 0.7214. After applying coverage, the densest 90% led on that metric for both. The two populations answer different questions about the complete clustering and the programs available for downstream use.

The four splits share restarts. They measure sensitivity to regrouping the same candidates. They provide exploratory evidence about these particular banks. A fresh cohort or additional independent fits would be needed to establish generalization.

## Timing

VIPER reported 1 minute 1 second for the count-bank run, 7 minutes 27 seconds for consensus and 11 minutes 35 seconds for scoring through verification. Input resolution and asynchronous cloud publication have separate clocks. The scalar path in this VIPER revision checks the Lean executable when obtaining its identity and again before starting the process. Repeated reads of the 132 MiB verifier were visible during scoring. These timings describe this Work 2 run.

## Evidence and verification scope

The [binary Lean checker](../../lean/ExactKMeans.lean) decodes each retained candidate matrix once and checks all ten final assignments, rounded centroids and inertias in parallel. This covers 81 fits and 810 starts. The [swap checker](../../lean/CnmfRepresentationScores.lean) verifies full-bank masks and computes cross-restart cosine enclosures. Python checks the assignment dual certificates, inventories and common axes. VIPER certifies rational endpoint reductions and the comparison requires both endpoints of every reported mean to round to the same binary64 word. These checks cover the measured outputs. The original NMF optimization and initialization trajectories remain empirical.

The consensus artifacts preserve restart IDs, neighbor witnesses, density intervals, ordered starts, labels, centers, inertia and verifier digests. Stage `compare` publishes `results` with metric references, split matches and external alignments, and `evidence` with the complete swap inventory.

| Artifact | SHA-256 |
| --- | --- |
| Linear Double | `d783f05bf583fe1e74a5f8364067adab1dee23213cf89523d68bc37a08ad7523` |
| NB10 | `80ecb13a740e1de43e8ba47235b2befb78f34218a4c32d1bdba5641c27856c6d` |
| Poisson Clip | `bffce37f93bb16b080e4836c470f6f3b7347b34695ae02a39e90a18c3b8abc42` |
| Results | `30c627fce25fb02cbdb655571668dafc1f88d6b71c9acc00d4b9f34a40bdf317` |
| Swap evidence | `72a597ea525c73b17e29d9f54ddf9baa61256cc5cd05f3e3d0f76f6e9dfb6ee6` |
