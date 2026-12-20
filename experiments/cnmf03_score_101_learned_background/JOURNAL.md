# CNMF-03b — Joint nonnegative background

## Question

Can a learned per-gene background separate baseline expression from cell-varying programs without clipping the observations?

## Inputs and provenance

- **Run ID:** `01MA8R19893RABJHX6Z33GYSG6` (consensus, scores, common-target fidelity).
- Fit run: `01MA8Q128A28T50PSKCF18BB5D`, stage `fit_learned_background`, artifact `candidates`.
- Fit implementation: `3de6499`; score implementation: `5a6b59b`.
- Untreated 101 candidate fit: `01MA7S7X3TNGKFYCSGD18ZR8EJ`; shared coefficient fit: `01MA8FYZ9QFKP7EPF1A9T299AR`.
- The train and development preparation digests are `957eb247d50a66f776549d6c1a4fd6c64ff8ff8cfa7b57ce8f199320b9dd3ee3` and `9b3e35555b0ca93e46c9fdf65b71c75012197346d07f8730c469d277fa7473c7`.
- Exact references: [background fit and score receipts](../cnmf_nuisance/worker_b_background_receipts.json).

## Methods

Fit the nonnegative 101 representation directly with a nonnegative per-gene offset $b$:

$$
\min_{W,H,b\ge 0}\frac12\|Z-\mathbf 1 b^\top-WH\|_F^2.
$$

Conditional on the other blocks, the unique fitted background is

$$
b_g=\max\left(0,\frac1{|T|}\sum_{i\in T}(Z_{ig}-(WH)_{ig})\right).
$$

Alternate the original multiplicative factor updates with this conditional background solution. The decoder fixes the coordinate-wise median of the twelve fitted backgrounds when inferring train and development usages. The data themselves remain uncentered and nonnegative.

All three arms use the frozen 101 training/development cells and 2,000-gene panel. Each joint fit has 12 restarts, rank 30, a 500-update cap, seed 9, and zero program and usage penalties. The primary policy uses three-neighbor density threshold 0.7214, ten exact Lloyd starting points, and at least nine of twelve restarts represented per retained cluster. Fixed consensus programs are used to infer train and development usage separately; a training-only ridge decoder predicts the common untreated normalized-log development target. Dixit correspondence is positive one-to-one Spearman matching against mean-z-difference signatures at the 11- and 17-state resolutions, divided by the number of reference states. No confirmation data were used.

## Results

| Programs | Consistency | Separation | Coverage | Dixit-11 | Dixit-17 | Dev. RMSE | Dev. nuisance association |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 24 | 0.815491 | 0.530529 | 0.920139 | 0.232289 | 0.231875 | 0.340577 | 0.055151 |

## Interpretation and scope

The learned offset slightly improves development RMSE relative to untreated 101 (0.340731) but fails to reproduce the structural improvements from intercept clipping or Poisson projection. Both biological correspondence endpoints are weaker than untreated. The nuisance association here measures the original expression input because the background is constant across cells; it is not an association estimate for an isolated learned program component.

This experiment distinguishes explicitly modeling background from forcing programs to explain deviations above a removed baseline. The joint factorization is nonconvex despite the exact conditional background solution. No causal inference follows from this comparison.

The producing VIPER run was observed verified; cloud publication was queued. This journal is reconstructed from its retrieved score and fidelity outputs. A separate online journal-publication receipt has not been verified.
