# CNMF-01 — Exact consensus membership factorial

**19 December 2026 · Completed reusable clustering experiment; CNMF-01 remains open.** [Governing contract](../../contracts/cnmf-ablation.md#cnmf-01--density-filtering--restart-coverage) · [Calibration evidence and cutoff decision](../cnmf_density_calibration_v2/JOURNAL.md) · [Frozen thresholds](../cnmf_density_calibration_v2/thresholds.json).

## Question and hypothesis

Does geometric prefiltering change the membership and restart support of consensus clusters? The outcome is a set of fixed memberships for the subsequent full mask-aware separation and recovery diagnostic, rather than a choice of a winning threshold.

## Inputs and provenance

The authenticated remove-intercept/clip 360-candidate bank, the published density calibration run `01MA7B6EHS8MPCW4ZTJ12713YF`, artifact `density_calibration` from `calibrate_density`, and the committed rational cutoff manifest are shared across all fits. Every stage preserves the original occurrence IDs and ordered 2,000-gene axis. The run ID and verified output digests appear in Results.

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

Run `01MA7BV6MRCJPVFTF09ESC6CMH` failed before any clustering: VIPER disallows terminal diagnostic outputs as stage inputs. The revised plan reproduces the calibration with a build stage and binds its output directly. Thresholds and comparison policy remain unchanged. Run `01MA7C24KJKEKN1ATGS5KSM57W` failed during artifact selection because the replay output name differed from its declaration; the corrected runner uses `density_calibration`.

## Results

Published run: `01MA7C4SK9ZRTDME63734EZJJJ` (experiment `cnmf_filter_consensus_v3`, variant `remove_intercept_clip`), source `6bcb27f5d9a872a9e962d9b6a01caab23138ec35`. VIPER verified the run and published 17/17 snapshots (29.7 MiB); the launcher exited successfully after 296.66 s, including publication and report retrieval. All 40 initializations passed the final-state Lean replay. This establishes the certified final state for each initialization, rather than global K-means optimality or verification of every intermediate iteration.

| Density condition | Cutoff | Candidates | Mean distinct-restart coverage over all 30 clusters | Clusters with coverage ≥ 70% |
|---|---:|---:|---:|---:|
| Unfiltered | ∞ | 360 (100%) | 313/360 = 86.94% | 25 |
| Conservative | 0.7833 | 342 (95%) | 101/120 = 84.17% | 26 |
| Primary | 0.7214 | 324 (90%) | 37/45 = 82.22% | 23 |
| Aggressive | 0.6421 | 288 (80%) | 31/40 = 77.50% | 20 |

Relative to the unfiltered condition, conservative filtering reduces the mean coverage by 2.78 percentage points while increasing the retained-cluster count by one. Primary filtering reduces mean coverage by 4.72 percentage points and retains two fewer clusters; aggressive filtering reduces mean coverage by 9.44 percentage points and retains five fewer. Cluster labels belong to each fit independently; their numeric identities cannot identify matching programs across conditions.

### Verified artifact inventory

Each output below was independently retrieved through VIPER after publication and hashed over its serialized bytes.

| Stage | Output | SHA-256 |
|---|---|---|
| `fit_unfiltered_consensus` | `clustering` | `8f7681285d42852b86b4a8d708729e1dc9be938f0a7178fa3dca2a207c9700b5` |
| `fit_conservative_consensus` | `clustering` | `a3984fb207d2d6d60b1c5c6d1e96867412c5412e38b2524e818841e194ed8ef2` |
| `fit_primary_consensus` | `clustering` | `744dcac6a835619c977963cbc8e6a1e0056358f2c67f8f3a784f58d4ddbddd36` |
| `fit_aggressive_consensus` | `clustering` | `381c495cf14768d839552ea1615dfd4a47c5aefdce2db0265d84a53341f3e0a7` |
| `summarize_filter_memberships` | `membership_summary` | `21f54167ae070cb20bd570dfaf581e8a5b3e89811eb8e29c89b07a88832ac975` |

The summary stores all 30 restart counts and the exact list of coverage-retained cluster IDs for every condition. The four fit artifacts preserve the original candidate IDs, per-start initial candidate IDs, assignments, rounded centers, exact inertia, iterations, selected start, and input, calibration and verifier digests.

## Interpretation and next gate

Mean restart coverage decreases as geometric exclusion becomes more aggressive for this frozen bank. The conservative condition's increase in retained-cluster count merits investigation but does not establish improved program quality. These measurements do not adjudicate our primary true-cosine separation endpoint. Keep all four memberships frozen; independently verify the coverage and density masks at the structured population level, measure mask-aware true cosine separation and consistency across the complete eligible candidate population for each density × coverage condition, then run the declared split-restart recovery diagnostic. Only after those gates can we select the filtering policy for the next cNMF tranche. No NMF refit was required for this membership experiment.
