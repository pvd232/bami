# Does rounding the Linear Double intercept change the learned programs?

## Inputs and provenance

Run ID: `01MAAZJRA46X32KRB6YPS5BC81`

The `compare_programs` stage reads all four artifacts from [paired fit 01MAAZA3RS6VW04W77WC2Z6143](../linear_double_programs/runs/paired/01MAAZA3RS6VW04W77WC2Z6143/resolved.yaml).

| Producer stage | Artifacts |
| --- | --- |
| `paired_fit` | `regression` and `mean` |
| `consensus_regression` | `consensus` for the fitted intercept |
| `consensus_mean` | `consensus` for the correctly rounded mean |

The fit used `prepare_cnmf_expression.train` from `01MAAXNYN03B5C2BVT5A5ZDE3E` and `compare.terms` and `compare.comparison` from [01MAAYVSTSVEY4X95713QD8RJW](../linear_double_invariance/JOURNAL.md). Both encoded input digests matched that earlier experiment. The [fit](../linear_double_programs/fit.py) and [comparison](../linear_double_programs/compare.py) ran on the BAMI VM with VIPER `aac0f5e3`.

## Methods

For 8,369 training controls, use the same 2,000 genes and 4,000 signed channels. Compare the regression intercept with the exact mean of the stored scaled expression, rounded once to binary32. Pair the 12 restarts by the same CUDA generator state, seed 9 and initial draw order. Each restart fits 30 programs for 500 updates. Compare candidate vectors in their original restart and program slots.

Apply the production density filter and all ten checked K-means initializations separately to each bank. Retain a cluster when at least nine distinct restarts support it. Compute the adjusted Rand index on the common density survivors. Match retained centers one to one by maximizing total cosine similarity. Compare each pair's candidate membership, restart coverage and top 20 signed features. Break feature ties by the original channel order.

## Results

The lowest candidate cosine was 0.99999993853 and the median was 0.999999999993. Mean training RMSE was 0.6927936160 for regression and 0.6927936134 for the mean. Both fits completed 500 updates. The relative L2 change in normalized candidate weights was 0.00002517.

| Decision | Regression | Correctly rounded mean |
| --- | ---: | ---: |
| Density of candidate 359 | 0.72139747 | 0.72140234 |
| Candidates below 0.7214 | 338 | 337 |
| Winning initialization, numbered 1 to 10 | 10 | 8 |
| Programs supported by at least nine restarts | 24 | 23 |

Only candidate 359 (restart 12, slot 30) crossed the cutoff. The seed was fixed, yet each of the ten K-means++ runs selected a different sequence of initial centers across the two inventories. The adjusted Rand index was 0.74332 on 337 common candidates.

Metric: population_rate
Stage: compare_programs
Across both arms, 313 candidate slots belonged to a retained cluster in at least one arm. Of these, 277 belonged to a retained cluster in both. VIPER checked this fraction against its Lean population rate specification.

The [comparison report](runs/paired/01MAAZJRA46X32KRB6YPS5BC81/resolved.yaml) identifies the `effect` artifact. It records 23 matched pairs. The median cosine was 0.996094 and the median overlap was 19 of 20 top features. Fifteen pairs exceeded 0.99 cosine. Eight pairs had identical candidate membership. Nineteen pairs were mutual nearest neighbors. Regression cluster 24 was unmatched. The weakest forced pair (regression 25, mean 0) had cosine 0.481335 and zero top-20 overlap. Cluster IDs are zero-based. A weak forced match can represent distinct programs.

## Filter sensitivity

The [exchange run 01MAAZJRF9SBHCBQM5BRHTR032](../linear_double_filter/runs/paired/01MAAZJRF9SBHCBQM5BRHTR032/resolved.yaml) consumed the same four artifacts. Its [exchange stage](../linear_double_programs/filter.py) took each saved set of density bounds and used it to select the same candidate slots from the other fit. It reran all ten checked initializations under each fixed selection. The `crossed` and `assignments` outputs contain the comparisons, labels, centers, and selection results.

| Candidate slots used for clustering | Regression weights | Mean weights |
| --- | ---: | ---: |
| 338, including candidate 359 | 24 retained | 24 retained |
| 337, excluding candidate 359 | 23 retained | 23 retained |

With either list fixed, changing weights preserved all ten initialization sequences and final assignment vectors, the winning initialization, and every retained cluster ID. Both adjusted Rand indices were 1. The lowest matched cosine across these comparisons was 0.999999999669. Candidate 359 belonged to regression cluster 24, the unmatched cluster.

## Interpretation and decision

For this split and seed, the change in candidate eligibility explains the discrete change in consensus. The small numerical differences in fitted weights persist with membership fixed. The correctly rounded mean is the natural target for gene centering. Treat its adoption as a new baseline and regenerate the bank. Keep the original fit for reproducibility. This experiment leaves downstream predictive performance and sensitivity across seeds open.
