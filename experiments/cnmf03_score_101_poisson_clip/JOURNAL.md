# CNMF-03b — Positive Poisson Pearson residuals

## Question

Can a count-dependent noise scale improve activity-program recovery relative to expression-scale intercept clipping?

## Inputs and provenance

- **Run ID:** `01MA8PG21AA8V6224TS3CCZWZE` (consensus, scores, common-target fidelity).
- Fit run: `01MA8PFAZXYN4Y50ZEPSQD6S36`, stage `fit_poisson_clip`, artifact `candidates`.
- Fit implementation: `7d0c18b` and `32de7fe`.
- Untreated 101 candidate fit: `01MA7S7X3TNGKFYCSGD18ZR8EJ`; shared coefficient fit: `01MA8FYZ9QFKP7EPF1A9T299AR`.
- The train and development preparation digests are `957eb247d50a66f776549d6c1a4fd6c64ff8ff8cfa7b57ce8f199320b9dd3ee3` and `9b3e35555b0ca93e46c9fdf65b71c75012197346d07f8730c469d277fa7473c7`.
- Exact references: [background fit and score receipts](../cnmf_nuisance/worker_b_background_receipts.json).

## Methods

For raw UMI counts $C_{ig}$ and full-library exposure $L_i>0$, the training-only Poisson model is $C_{ig}\sim\operatorname{Poisson}(L_i\lambda_g)$. Differentiating its log likelihood gives the unique positive rate estimate (for positive gene totals),

$$
\widehat\lambda_g=\frac{\sum_{i\in T} C_{ig}}{\sum_{i\in T} L_i},
\quad
X_{ig}=\max\left(0,\frac{C_{ig}-L_i\widehat\lambda_g}{\sqrt{L_i\widehat\lambda_g}}\right).
$$

The rate is frozen for development; means and residuals are computed in binary64 before casting once to binary32. This is one-sided projection rather than the symmetric residual truncation often used in normalization literature. No additional expression variance scaling or finite dispersion is applied to the residuals.

All three arms use the frozen 101 training/development cells and 2,000-gene panel. Each joint fit has 12 restarts, rank 30, a 500-update cap, seed 9, and zero program and usage penalties. The primary policy uses three-neighbor density threshold 0.7214, ten exact Lloyd starting points, and at least nine of twelve restarts represented per retained cluster. Fixed consensus programs are used to infer train and development usage separately; a training-only ridge decoder predicts the common untreated normalized-log development target. Dixit correspondence is positive one-to-one Spearman matching against mean-z-difference signatures at the 11- and 17-state resolutions, divided by the number of reference states. No confirmation data were used.

## Results

| Programs | Consistency | Separation | Coverage | Dixit-11 | Dixit-17 | Dev. RMSE | Dev. nuisance association |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 27 | 0.939575 | 0.826273 | 0.962963 | 0.245456 | 0.220421 | 0.343653 | 0.052173 |

Compared with untreated 101 (23 programs, consistency 0.820180, separation 0.532612, Dixit-11 0.245623 and Dixit-17 0.237916), the geometric gains are substantial while biological correspondence is unchanged at the coarse resolution and lower at the fine resolution.

## Interpretation and scope

Retain this as a stability-focused comparator, not a biological winner. The Poisson likelihood has a unique positive optimum for each rate; joint NMF does not inherit a global optimization guarantee. Residual clipping also discards below-expectation deviations. An independent signed-Poisson arm would isolate the effect of retaining both directions. See Lause, Berens and Kobak (2021), [Analytic Pearson residuals](https://doi.org/10.1186/s13059-021-02451-7), for the distinct symmetric and overdispersed residual approach.

The producing VIPER run was observed verified; cloud publication was queued. This journal is reconstructed from the verified run's retrieved score and fidelity outputs. A separate online journal-publication receipt has not been verified.
