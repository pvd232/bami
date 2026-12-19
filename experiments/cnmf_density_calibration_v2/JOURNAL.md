# CNMF-01 — Density calibration

**19 December 2026 · Completed exploratory calibration; VIPER verified and published.** [Campaign contract](../../contracts/cnmf-ablation.md#cnmf-01--density-filtering--restart-coverage) · [Campaign journal](../cnmf_ablation/JOURNAL.md) · [Frozen cutoffs](thresholds.json).

## Question and hypothesis

Do isolated candidates occupy a sufficiently separated upper tail of the nearest-neighbor distance distribution to permit a reproducible pre-clustering exclusion rule? Establish the thresholds using geometry alone. Separation, restart coverage and recovery remain downstream outcomes.

## Inputs and provenance

- **Run ID:** `01MA7B6EHS8MPCW4ZTJ12713YF`, experiment `cnmf_density_calibration_v2`, variant `remove_intercept_clip`, stage `calibrate_density`, output `density_calibration`.
- **Source revision:** [`a8ce09bfbd4bae8509ff9093e977bfc847399a5a`](https://github.com/pvd232/bami/commit/a8ce09bfbd4bae8509ff9093e977bfc847399a5a). [Diagnostic](../../src/bami/diagnostics/cnmf_density.py) and [launcher](../../scripts/cnmf_density.py).
- **Input bank:** run `01MA6FWJRNNB73PBVV64BGYM6B`, stage `fit_remove_intercept_clip`, artifact `candidates`, SHA-256 `ad810a0fc4ecdd2e1d8ce8efa1d4bf708662fb2b18bcd9b2714b56f15e6d9ef0`. VIPER's historical producer verification rejected the old metric signature (`VR-ENTRY`); the new run admits the exact digest-checked bytes as a declared external TRAIN input. This proves content identity with the recorded bank; complete historical producer lineage remains unresolved.
- **Output SHA-256:** `6d8ad6defcd31b4013b140510e6436d2ce09d408928beb010dc7d550ecb1d46d`. **Checker SHA-256:** `387d55f0e32534112d7c6ead56dad8ced5952439879e3a18e69dd87cdcb7c43f`.
- **Resolution:** run-spec SHA-256 `0fbe2d0c219282eb184520e427971aead4ae70bfbf1f927fed161761d191655f`; resolved-attempt SHA-256 `d204b3d6024e2dc2dfd058b9ea7c8edb2cc9b1d4946ba6282e6d92b47e3e03c1`; attempt 1 succeeded at 14:27:47 UTC. Cloud publication verified 7/7 snapshots (4.4 MiB). Use the run ID and stage/field selector to retrieve its immutable records from VIPER.
- NVIDIA L4, binary32 stored candidates, GPU binary64 screening with independently verified integer distances and rational density enclosures. The named verifier is a child executable; the stage declares unrestricted file access and authenticates its candidate bytes. This access declaration explicitly differs from the failed declared-access attempt.

## Formal methodology

Let $R=12$ be the restart count, $K=30$ candidate programs per restart, $p=2{,}000$ ordered genes, and $N=RK=360$. For $r\in\{0,\ldots,R-1\}$ and $k\in\{0,\ldots,K-1\}$, the occurrence identifier is $i=rK+k$ and $g_i\in\mathbb R_{\ge0}^p$ its stored L2-normalized binary32 vector. Set $L=\max(1,\lfloor0.3R\rfloor)=3$. Let $N_L(i)$ contain the $L$ distinct other occurrences with smallest Euclidean distance, ties resolved by stable ID.

```math
\rho_i=\frac{1}{L}\sum_{j\in N_L(i)}\|g_i-g_j\|_2,\qquad i\in\{0,\ldots,N-1\}.
```

[CandidateDensity](../../src/bami/diagnostics/candidate_density.py) proposes neighbors on CUDA. Lean independently decodes the original stored binary32 values, verifies nearest-neighbor membership and returns inclusive rational enclosures $\ell_i\le\rho_i\le u_i$. [Recovery.average and PopulationRate.rate](../../src/bami/proofs.py) certify the scalar mean endpoint and zero-density share formulas on the supplied values. The structured checker establishes the input intervals separately.

For nearest-rank probability $q\in(0,1]$, let $m=\lceil qN\rceil$. Sorting each set of interval endpoints independently yields $\ell_{(m)}\le\rho_{(m)}\le u_{(m)}$, where parentheses denote ascending order statistics. A strict cutoff $\tau$ between $u_{(m)}$ and $\ell_{(m+1)}$ makes all $N$ filtering decisions determinate and retains exactly $m$ candidates. The saved artifact includes each neighbor occurrence, exact squared distance, and density enclosure. The order-statistic and threshold summaries below are checked directly against that published artifact; scalar VIPER formula certificates and structured density verification have distinct scopes.

## Results

| Quantile | Density (rounded) |
|---|---:|
| Minimum | 0.08487348 |
| P10 | 0.13475532 |
| P25 | 0.23071405 |
| P50 | 0.39755937 |
| P75 | 0.61678848 |
| P80 | 0.64147984 |
| P90 | 0.71956224 |
| P95 | 0.78279770 |
| Maximum | 0.92476093 |

Mean density: **0.42580807**. Zero-density share: **0/360**. Maximum enclosure width: $2^{-128}$ (approximately $2.94\times10^{-39}$). Both exact mean endpoints and every original density enclosure remain in the VIPER artifact.

## Decision: freeze before clustering

| Condition | Exact cutoff | Left upper (rounded) | Right lower (rounded) | Retained | Removed |
|---|---:|---:|---:|---:|---:|
| Aggressive sensitivity | 0.6421 | 0.64147984 | 0.64270232 | 288 | 72 |
| **Primary** | **0.7214** | **0.71956224** | **0.72325251** | **324** | **36** |
| Conservative sensitivity | 0.7833 | 0.78279770 | 0.78374354 | 342 | 18 |

The [frozen manifest](thresholds.json) retains the exact rational boundary endpoints, thresholds and per-restart removed counts. For the primary arm, removed counts in original restart order are (1, 1, 4, 5, 2, 3, 5, 4, 1, 3, 3, 4); every restart remains represented.

The maximum gap among these three predeclared rank neighborhoods occurs at P90. The primary choice follows the proposed 90% survivor target and preserves all restart identities. Freeze the absolute rational cutoff 3607/5000 before cluster assignments or separation outcomes are examined. Evaluate the two adjacent sensitivity conditions without selecting a threshold retrospectively.

## Next experiment

Use the same authenticated bank and calibration artifact for the two full-bank consensus fits: unfiltered and primary density-filtered. Compare each with restart coverage disabled/enabled to form the four-arm factorial; sensitivity runs reuse the unfiltered fit. Use 30 clusters, ten common-seed initializations, exact GPU centroid updates and independently certified final assignments, centroid rounding and inertia. Preserve original occurrence IDs and use distinct-restart coverage rather than candidate multiplicity. Review the mask-aware separation/recovery inventory before publication as a verified comparison.

## Operational evidence

The first VIPER run `01MA7B091HVRCY999NVX0DJF30` failed because the declared Python file-access boundary correctly rejected the verifier's child process. The revised experiment records the supported access policy, exact checker digest, and new immutable specification. The existing Lean exporter refreshed six generated fingerprints before execution; mathematical definitions remained unchanged. The run executed and passed VIPER's run verifier before cloud publication. No NMF fit or K-means fit was performed in this calibration.
