# CNMF-03b — Separate positive and negative expression channels

## Question

Does retaining expression below the fitted gene baseline improve biological correspondence rather than merely increasing geometric separation?

## Inputs and provenance

- **Run ID:** `01MA8R8ZNTPM5BJ1PR90HY83JC` (consensus, scores, common-target fidelity).
- Fit run: `01MA8PZXVXR45WQT2HM5MKND1N`, stage `fit_signed_channels`, artifact `candidates`.
- Fit implementation: `3de6499`; score implementation and exact signed-coordinate Lean replay: `5a6b59b`.
- Untreated 101 candidate fit: `01MA7S7X3TNGKFYCSGD18ZR8EJ`; shared coefficient fit: `01MA8FYZ9QFKP7EPF1A9T299AR`.
- The train and development preparation digests are `957eb247d50a66f776549d6c1a4fd6c64ff8ff8cfa7b57ce8f199320b9dd3ee3` and `9b3e35555b0ca93e46c9fdf65b71c75012197346d07f8730c469d277fa7473c7`.
- Exact references: [background fit and score receipts](../cnmf_nuisance/worker_b_background_receipts.json).

## Methods

Let $Z$ denote library-normalized, unlogged, training-variance-scaled representation 101. Remove the training-fitted gene intercept $\widehat\alpha_g$ while leaving both nuisance slopes unapplied. For $R_{ig}=Z_{ig}-\widehat\alpha_g$, form

$$
R^+=\max(R,0),\quad R^-=\max(-R,0),\quad X=[R^+\mid R^-].
$$

NMF operates on 4,000 nonnegative channels; the 2,000 original genes retain an ordered positive and negative coordinate. The projected gene program is $H^+-H^-$, while cell usage $W$ stays nonnegative. The squared residual objective satisfies

$$
\|R^+-WH^+\|_F^2+\|R^--WH^-\|_F^2
=\frac12\|R-W(H^+-H^-)\|_F^2
+\frac12\||R|-W(H^++H^-)\|_F^2.
$$

This follows by applying the parallelogram identity to the two channel errors. The fit thus penalizes both signed deviations and their absolute magnitude. It does not establish which term drives biological correspondence.

All three arms use the frozen 101 training/development cells and 2,000-gene panel. Each joint fit has 12 restarts, rank 30, a 500-update cap, seed 9, and zero program and usage penalties. The primary policy uses three-neighbor density threshold 0.7214, ten exact Lloyd starting points, and at least nine of twelve restarts represented per retained cluster. Fixed consensus programs are used to infer train and development usage separately; a training-only ridge decoder predicts the common untreated normalized-log development target. Dixit correspondence is positive one-to-one Spearman matching against mean-z-difference signatures at the 11- and 17-state resolutions, divided by the number of reference states. No confirmation data were used.

The native 4,000-coordinate clustering and retained membership are frozen before the independent Lean replay of signed 2,000-coordinate internal geometry. Biological correspondence uses the exact rank ordering of binary32 channel differences on the original gene axis, including ties, rather than a rounded difference.

## Results

| Treatment | Programs | Consistency | Separation | Dixit-11 | Dixit-17 | Dev. RMSE |
|---|---:|---:|---:|---:|---:|---:|
| Untreated 101 | 23 | 0.820180 | 0.532612 | 0.245623 | 0.237916 | 0.340731 |
| Intercept clip | 21 | 0.892355 | 0.704073 | 0.261166 | 0.229153 | 0.343620 |
| Full regression clip | 22 | 0.895237 | 0.714567 | 0.256869 | 0.227805 | 0.344145 |
| [Poisson clip](../cnmf03_score_101_poisson_clip/JOURNAL.md) | 27 | 0.939575 | 0.826273 | 0.245456 | 0.220421 | 0.343653 |
| [Learned background](../cnmf03_score_101_learned_background/JOURNAL.md) | 24 | 0.815491 | 0.530529 | 0.232289 | 0.231875 | 0.340577 |
| Signed channels, original gene space | 24 | 0.789012 | 0.818538 | **0.271036** | **0.247024** | 0.342008 |

Signed native-space consistency and separation are 0.869260 and 0.612154, respectively; covered restart coverage is 0.920139. Native geometry is not directly comparable to the 2,000-dimensional treatments. Projected signed input nuisance association is 0.055151. The fine and coarse correspondence improvements relative to untreated are approximately 3.8% and 10.3%.

## Interpretation and next diagnostic

Signed channels improve both biological correspondence endpoints relative to the treatments in this comparison. The structural separation persists in the projected gene space, although projected consistency is lower than untreated. The results are compatible with the hypothesis that baseline clipping loses information about repression; the expanded feature geometry and its optimization effects remain alternative explanations.

Hold consensus membership fixed and compare biological correspondence from $H^+$, $-H^-$, $H^+-H^-$ and $H^++H^-$. Then compare positive-only and signed Pearson residuals using matched Poisson and finite-dispersion models. Such follow-ups are proposed and have not been observed completed. Freeze the selected protocol before independent confirmation and downstream perturbation evaluation.

The producing VIPER run was observed verified; cloud publication was queued. This journal is reconstructed from its retrieved score and fidelity outputs. A separate online journal-publication receipt has not been verified.
