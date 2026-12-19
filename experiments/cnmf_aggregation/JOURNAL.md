# Consensus mean, median and restart-balanced aggregation

**19 December 2026 · Proposed CNMF-05 development experiment.** [Campaign](../cnmf_ablation/JOURNAL.md) · [Execution tranches](../cnmf_ablation/EXECUTION_PLAN.md) · [Contract](../../contracts/cnmf-ablation.md#cnmf-05--consensus-aggregation).

## Question and hypothesis

With fixed memberships, does arithmetic averaging over candidate occurrences overweight restarts that supply several candidates? Coordinate medians are robust to outlying coordinates; equal-restart means assign each represented restart equal weight. Compare center-level recovery and usage fidelity while holding clustering fixed.

## Inputs and provenance

Pending authenticated finalist bank(s) and membership/selection artifacts from CNMF-01–04, and the same fixed split inventory. Record run IDs, stage/field selectors, original occurrence identities, ordered gene axis, cluster IDs and exact content digests. A historical-bank pilot may use the selected remove-intercept/clip source, labelled exploratory.

## Formal methodology

Let $R$ be the restart count, $K$ the within-restart program count, and $p$ the gene count. For cluster $a\in\{0,\ldots,K-1\}$, let $A_a$ be its assigned occurrence IDs, $G_{ar}\subseteq A_a$ the occurrences from restart $r\in\{0,\ldots,R-1\}$, and $R_a=\{r:G_{ar}\ne\varnothing\}$ the represented restart IDs. For candidate vector $g_i\in\mathbb{R}_{\ge0}^{p}$, $g_{ij}$ is its weight on gene coordinate $j\in\{1,\ldots,p\}$. Compare the three coordinate aggregations:

```math
h^{\mathrm{mean}}_{aj}=\frac{\sum_{i\in A_a}g_{ij}}{|A_a|},\quad
h^{\mathrm{median}}_{aj}=\mathrm{median}_{i\in A_a}(g_{ij}).
```

```math
h^{\mathrm{balanced}}_{aj}=\frac1{|R_a|}\sum_{r\in R_a}\frac{\sum_{i\in G_{ar}}g_{ij}}{|G_{ar}|}.
```

For an even number of candidates, the median averages the two middle ordered values. Reject empty memberships and nonpositive aggregate L1 norm. Apply the same L1 normalization to all center vectors before fixed-basis usage refits. Raw candidate assignments and separation remain identical, so candidate separation cannot discriminate the aggregators. Use independent split center matching, unmatched counts, nearest margins, shared-center identity failures, usage variation, common-target fidelity and biological reference diagnostics.

## Execution and certified evidence

Proposed stages: `aggregate_mean`, `aggregate_median`, `aggregate_restart_balanced`, `refit_fixed_usage_<aggregator>` where required and `compare_aggregation`. No new joint NMF fits. Prove mean and median order-statistic definitions, exact restart-balanced denominator, nonnegative outputs, L1 normalization domain, and invariance of candidate metrics under unchanged labels. Independently verify member inventories and coordinate outputs. Test unequal multiplicity, an outlier, even size, one row/restart, empty/zero norm and swapped membership.

## Results and interpretation

Pending center-level comparisons and fixed-usage results. If matched recovery and fidelity remain indistinguishable, keep the simpler current arithmetic mean.
