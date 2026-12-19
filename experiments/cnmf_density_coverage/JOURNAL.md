# Density filtering × restart coverage of the remove-intercept/clip candidate bank

**19 December 2026 · Proposed CNMF-01 exploratory experiment.** [Campaign](../cnmf_ablation/JOURNAL.md) · [Execution tranches](../cnmf_ablation/EXECUTION_PLAN.md) · [Contract](../../contracts/cnmf-ablation.md#cnmf-01--density-filtering--restart-coverage).

## Question and hypothesis

Does removing isolated candidate programs before clustering improve the distinction and independent recovery of transcriptional programs beyond filtering for recurrent restart support? Density targets local geometric isolation; restart coverage targets recurrence across independent initializations. They may interact: prefiltering changes memberships and can eliminate small genuine programs. Expect a gain in separation or recovery if isolation is noise, accompanied by a potential loss of coverage and biological fidelity. Measure both.

## Inputs and provenance

Source run ID: `01MA6FWJRNNB73PBVV64BGYM6B`.

- Stage `fit_remove_intercept_clip`, artifact `candidates`. The chosen full-control bank contains R=12 fits, K=30 candidates per fit, p=2,000 ordered genes, with original occurrence identity and initial RNG hash. The earlier full-control result was exploratory.
- Authenticate the candidate content digest, array dtype/shape, unique cell/gene lists, restart/component identities and config through the resolved VIPER selector. Use this one bank across all arms and preserve original stored binary32 coordinates.
- New run ID and source revision: pending. The historical stage resolved-spec SHA-256 is `f9d54256eb03a13258c5b58ee8dc907297fb7eefd9f62ee8dc018a7efa9150ff`; record the separate candidate digest before running.

## Formal methodology

Let $R=12$ be the restart count, $K=30$ the candidate count per restart, and $p=2{,}000$ the ordered gene count. Write $g_i\in\mathbb{R}_{\ge0}^{p}$ for the gene-weight vector of occurrence $i=rK+k$, where $r\in\{0,\ldots,R-1\}$ is the restart index and $k\in\{0,\ldots,K-1\}$ is the within-restart component index. Each occurrence appears once. The input is the stored L2-normalized bank; floating-point rounding can perturb its norms away from one.

For $L=\max(1,\lfloor 0.3R\rfloor)=3$, let $N_L(i)$ be the $L$ other occurrence IDs with smallest true Euclidean distance to $g_i$, ordered by exact squared distance and stable identity on ties. Define the mean distance for occurrence $i$:

```math
d_i=\frac1L\sum_{j\in N_L(i)}\|g_i-g_j\|_2.
```

Density retains occurrence $i$ iff $d_i<\tau$, where $\tau>0$ is the frozen absolute threshold. Compute exact membership and rational density enclosures via the independently replayed [candidate density code](../../src/bami/diagnostics/candidate_density.py). Calibrate τ on density values alone, using proposed 80th/90th/95th percentile neighborhoods as guidance; freeze a rational central cutoff and nearby sensitivity cutoffs before evaluating clustering outcomes. Preserve ties as explicit groups, exact strict threshold semantics, and survivor counts. A straddling enclosure requires refinement or an explicit unresolved arm.

Cluster the full or prefiltered bank with K=30 and ten seeded initializations of the exact GPU Lloyd implementation, using common seed policy; certify actual labels, centroids and inertia with [exact clustering](../../src/bami/diagnostics/exact_kmeans.py). For each cluster $a\in\{0,\ldots,K-1\}$, coverage equals $c_a/R$, where $c_a$ counts distinct represented restart IDs. A cluster with several candidates from one restart still contributes a single vote. Retain iff $10c_a\ge7R$ when coverage is enabled (at least 9 of 12).

| Arm | Density prefilter | Coverage postfilter |
|---|---|---|
| F00 | Off | Off |
| F10 | On | Off |
| F01 | Off | On |
| F11 | On | On |

Produce two clustering inventories and reuse each across coverage settings. Preserve discarded identities, labels and denominators. F10−F00 and F11−F01 measure density effects conditional on coverage; F01−F00 and F11−F10 measure coverage effects conditional on density. Interaction = F11−F10−F01+F00 for any scalar endpoint. Compare full and retained eligible true cosine separation, consistency, positive rate, count and coverage; 32 fixed complementary split pairs for development, with unmatched centers contributing zero to recovery. Recompute density/cluster assignment within each restart half; use the frozen absolute cutoff and R=6 in the neighborhood and coverage formulas. Existing historical full-control data supply descriptive evidence rather than independent cell-level confirmation.

## Execution and certified evidence

Proposed VIPER stages: `calibrate_density` (density records and exact enclosure distribution); `fit_unfiltered_consensus`, `fit_density_consensus` (labels, exact centroid/inertia checks and membership); `compare_density_coverage` (four arms, metrics and contrasts); `compare_filter_recovery` (fixed split inventory and matches). Bind calibration and candidate artifacts explicitly; preserve input-bound replay with the diagnostic. Reuse CandidateDensity, Cosine, RestartSimilarity, RestartCoverage, Recovery and exact clustering proof modules where their propositions cover the measurement. Add mask-aware coverage and full eligible inventory/replay before publishing certified comparisons. Check duplicate restart votes, strict equality, ties, missing/duplicate candidate IDs, altered threshold, insufficient survivors and empty eligible groups. Any unresolved quantity stays undefined.

## Results and interpretation

Pending authenticated run, figures (density distribution, separation/coverage and paired recovery contrasts), and exact metrics. Select a provisional filtering rule only after considering lost candidates/coverage and independent split recovery. Confirm on newly fitted banks.
