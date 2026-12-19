# CNMF-01 — Exact consensus membership factorial

**19 December 2026 · Planned reusable clustering experiment.** [Governing contract](../../contracts/cnmf-ablation.md#cnmf-01--density-filtering--restart-coverage) · [Calibration evidence and cutoff decision](../cnmf_density_calibration_v2/JOURNAL.md) · [Frozen thresholds](../cnmf_density_calibration_v2/thresholds.json).

## Question and hypothesis

Does geometric prefiltering change the membership and restart support of consensus clusters? The outcome is a set of fixed memberships for the subsequent full mask-aware separation and recovery diagnostic, rather than a choice of a winning threshold.

## Inputs and provenance

The authenticated remove-intercept/clip 360-candidate bank, the published density calibration run `01MA7B6EHS8MPCW4ZTJ12713YF`, artifact `density_calibration` from `calibrate_density`, and the committed rational cutoff manifest are shared across all fits. Every stage preserves the original occurrence IDs and ordered 2,000-gene axis. The run ID and output digests will be appended after verification.

## Formal methodology

Use four density conditions: unfiltered, primary 0.7214, aggressive 0.6421, and conservative 0.7833. For each condition cluster the surviving rows with 30 clusters, ten matched-seed k-means++ initializations and the exact GPU Lloyd update. [Independent Lean replay](../../src/bami/diagnostics/exact_kmeans.py) verifies final nearest-center assignments, coordinate-wise centroid rounding and squared inertia for every initialization. Retain all ten fit identities and choose the smallest certified inertia, resolving equality by first initialization order. Record the original occurrence at each initialization center. Reuse each clustered membership for both coverage settings.

Let $A_{rk}$ denote the selected label for original occurrence $(r,k)$ with restart $r\in\{0,\ldots,11\}$ and component $k\in\{0,\ldots,29\}$. The sentinel $-1$ records a density-excluded candidate. For cluster $a\in\{0,\ldots,29\}$, define
```math
c_a=\left|\{r:\exists k,\ A_{rk}=a\}\right|,\qquad
\mathrm{coverage}_a=c_a/12.
```
With coverage enabled, retain clusters iff $10c_a\ge84$ (at least nine distinct restarts). Otherwise retain all represented clusters. Record full counts and candidate retention, and certify scalar count and ratio arithmetic using existing specifications. Independent structured mask and coverage replay and complete true-cosine population measurements are subsequent gates; this result alone leaves CNMF-01 open.

## Execution

[Build and diagnostic](../../src/bami/diagnostics/cnmf_filter_consensus.py) · [Runner](../../scripts/cnmf_filter_consensus.py). A calibration replay build independently reproduces the published diagnostic bytes; each fit checks that exact SHA-256 against the frozen decision. Four separately declared builds emit cluster artifacts containing each initialization's candidate IDs, labels, centroids, exact inertia and iterations; a diagnostic records membership and coverage summaries. No joint NMF refit. Each fit uses the same archived random seed. Distinct candidate subsets lead to distinct initialization draws despite the common RNG policy.

## Operational record

Run `01MA7BV6MRCJPVFTF09ESC6CMH` failed before any clustering: VIPER disallows terminal diagnostic outputs as stage inputs. The revised plan reproduces the calibration with a build stage and binds its output directly. Thresholds and comparison policy remain unchanged.

## Results

Pending VIPER publication and inspection of the cluster artifacts.
