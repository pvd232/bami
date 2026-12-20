# CNMF-03b — Sign and residual-scale mechanism screen

## Background and scope

The verified representation-101 signed-channel bank improved both coarse and fine Dixit correspondence over intercept clipping and positive-only Poisson residuals. This exploratory screen tests whether preserving the negative channel, altering its relative contribution, and accounting for finite count overdispersion improve the development endpoints. It is a separate screen, not a completed VIPER-certified experiment; no synthetic run ID is assigned.

## Inputs and provenance

- Verified signed baseline: score run `01MA8R8ZNTPM5BJ1PR90HY83JC`; verified positive-only Poisson baseline: score run `01MA8PG21AA8V6224TS3CCZWZE`.
- Frozen training and development SHA-256 digests: `957eb247d50a66f776549d6c1a4fd6c64ff8ff8cfa7b57ce8f199320b9dd3ee3` and `9b3e35555b0ca93e46c9fdf65b71c75012197346d07f8730c469d277fa7473c7`.
- Unchanged solver implementation at `5a6b59bf388669e47db9ee1a8aa28f8543c0992c`. [Exact executed source](screen.py), [score outputs](results.json), [cloud artifact digests](SHA256SUMS).
- Device: NVIDIA L4; detached sweep completed 2026-12-20 04:10 UTC. All twelve new arms and two saved-bank baseline comparisons produced results.
- Cloud storage prefix: `gs://bami-viper-495543090294/viper/pvd232/bami_fresh_20261214/exploratory/cnmf03b-mechanism-screen/`. Upload reported success at 04:10:01 UTC. This prefix is outside the active VIPER discovery catalog; the checksum inventory permits independent verification. The original result JSONL is preserved there; results.json is the parsed presentation of its 14 records.

## Methods

For each frozen residual matrix $R$, fit either $R^+$ alone or the concatenation $X=[R^+\mid wR^-]$ with $w\in\{0.5,1,2\}$. This is a weighted-channel Frobenius objective. The biological interpretation uses $\widehat H^+-\widehat H^-/w$ to undo the artificial negative-channel scale, while the ridge decoder infers nonnegative usage in its native fitted geometry.

For count models, estimate the positive Poisson rates $\widehat\lambda_g=\sum_{i\in T}C_{ig}/\sum_{i\in T}L_i$, set $\mu_{ig}=L_i\widehat\lambda_g$ and compute Pearson residuals

$$
R_{ig}=\frac{C_{ig}-\mu_{ig}}{\sqrt{\mu_{ig}+\mu_{ig}^2/\theta}}.
$$

The Poisson case takes infinite $\theta$; finite overdispersion arms use fixed $\theta=100$ or $10$. Selected arms additionally cap residual magnitudes at 10. The linear arms subtract the frozen training-fitted intercept in representation 101, and the full OLS arm also removes the two nuisance slopes. Preparation and count-model quantities are estimated from training only.

Use twelve paired seed-9 restarts at rank 30, 500 updates, zero penalties, ten exact GPU Lloyd initializations, a three-neighbor density threshold of 0.7214 and coverage of at least nine restarts. Density, inertia, rank matching and common-target RMSE are exploratory floating64 calculations rather than independent Lean-certified measurements; fixed-basis development fidelity uses the existing training-only ridge decoder. Recomputed baseline correspondence matches the earlier verified values to floating-point precision. The grid is fixed before any new fits, development scores guide exploration, and confirmation remains untouched.

## Results

| baseline_signed_channels | 24 | 0.271036 | 0.247024 | — |
| baseline_poisson_clip | 27 | 0.245456 | 0.220421 | — |
| poisson_signed | 29 | 0.276917 | 0.249025 | 0.342630 |
| nb100_signed | 28 | 0.275788 | 0.252189 | 0.342701 |
| nb100_clip | 26 | 0.249466 | 0.222731 | 0.343530 |
| full_ols_signed | 21 | 0.256970 | 0.234587 | 0.343500 |
| nb10_signed | 28 | 0.274051 | 0.257161 | 0.342486 |
| nb10_clip | 28 | 0.275523 | 0.234370 | 0.343039 |
| linear_signed_half_negative | 24 | 0.277737 | 0.246023 | 0.342661 |
| linear_signed_double_negative | 24 | 0.294317 | 0.263506 | 0.341125 |
| poisson_signed_cap10 | 23 | 0.270093 | 0.233303 | 0.342400 |
| nb100_signed_cap10 | 24 | 0.273083 | 0.235008 | 0.341853 |
| poisson_signed_half_negative | 28 | 0.272008 | 0.245562 | 0.343287 |
| poisson_signed_double_negative | 22 | 0.243167 | 0.221806 | 0.342958 |

### Fixed-membership projection ablation

Use the saved equal-weight signed baseline consensus with its unchanged membership and coverage. Compare activation alone, negative activation (repression) alone, signed difference and unsigned magnitude.

| positive | 0.258861 | 0.236224 |
| negative | 0.263826 | 0.238737 |
| signed | 0.271036 | 0.247024 |
| magnitude | 0.180965 | 0.171499 |

Both directions contribute: the signed difference outperforms either separately, and unsigned magnitude scores substantially lower. This supports a directional-information explanation for the improvement, although the reweighting experiments also alter the fit geometry.

## Interpretation

Linear signed residuals with twice the negative-channel scale are the strongest arm on both biological correspondence endpoints. This improves coarse correspondence from 0.271036 to 0.294317 and fine correspondence from 0.247024 to 0.263506, while common-target development RMSE improves from the previously verified signed baseline's 0.342008 to 0.341125. Greater negative weighting does not generalize to Poisson residuals, where a factor of two is worse on both benchmarks. Finite-dispersion signed count residuals show a coarse/fine tradeoff and the signed $\theta=10$ arm has the best fine correspondence among the unweighted count-based arms. Full OLS signed regression underperforms intercept-only signed residuals. The magnitude-only projection is weak even in the best weighted arm.

These are development-driven comparisons, not causal evidence or a finalized representation. Carry forward the linear signed double-negative configuration, equal-weight signed linear baseline, and the signed count comparators for independently verified fitting and held-out perturbation evaluation. In particular, the weight of two is a selected development hyperparameter, not a universal prescription. VIPER run and journal publication for these new configurations require a subsequent authenticated experiment using the same inputs, frozen grid and actual verification gates.
