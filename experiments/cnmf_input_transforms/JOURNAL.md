# Library normalization × log1p × gene-wise variance scaling

**19 December 2026 · Proposed CNMF-02 development experiment.** [Campaign](../cnmf_ablation/JOURNAL.md) · [Execution tranches](../cnmf_ablation/EXECUTION_PLAN.md) · [Contract](../../contracts/cnmf-ablation.md#cnmf-02--library-size--log1p--variance-scaling).

## Question and hypothesis

Which input representation supports additive, independently recoverable transcriptional programs? Library scaling controls differences in cell totals, log1p compresses high expression, and gene-wise variance scaling changes the objective's gene weighting. Their effects may interact. The scientific reference is Kotliar et al. (2019), [eLife 8:e43803](https://doi.org/10.7554/eLife.43803); count variance scaling is a reference at BAMI's fixed panel and solver, rather than a complete replication.

## Inputs and provenance

Pending CNMF-00 training/development/confirmation selectors with ordered cells, training-selected genes, full-atlas counts and library sizes, seed/RNG hashes and frozen comparison policy from CNMF-01. Record each resolved run ID, source stage, artifact, digest, BAMI/VIPER revision and environment. All eight arms share the panel and training cells; nuisance regression and both penalties are disabled.

## Formal methodology

For training cell i and selected gene j, raw count C_ij≥0 and full-axis library size L_i>0. For binary factors l,g,s, define B_ij=C_ij when l=0 and 10000C_ij/L_i when l=1. Define Y_ij=B_ij when g=0 and log(1+B_ij) when g=1; define X_ij=Y_ij when s=0 and Y_ij/σ_j when s=1, where σ_j is the training standard deviation of gene j's Y values under a frozen convention. Declare one shared eligibility policy for zero σ; report excluded genes, retaining the same ordered gene set in every arm. No centering. Apply learned scale to later cells.

Fit all 2³=8 representations with identical joint NMF config (12×30 restarts/programs, zero penalties) and common seeds. On scaled Y, Frobenius loss in X equals the sum of Y-space squared residuals weighted by 1/σ_j². Factorial contrasts use the complete signed contrast formula in the campaign journal; retain all seven main/interaction effects, with arm-specific eligible tuple counts.

## Execution and certified evidence

Proposed VIPER stages: `prepare_transform_statistics`, eight `transform_<lgs>` and `fit_<lgs>` builds, `compare_input_transforms` diagnostic. Persist input matrices or immutable references, variance scales, candidate banks, actual convergence/bound statistics, exact coverage/separation and fixed-split recovery. Compare fixed-basis usages via common-target normalized-log reconstruction with a training-only decoder; own-scale RMSE is descriptive separately. Prove rational positive scaling and weighted loss identity, complete design and contrast bounds; log1p and floating-point SD need declared numerical correspondence rather than a rational exactness claim. Check zero variance, zero library size, axis mismatch, wrong arm, double log and training leakage.

## Results and interpretation

Pending 8 banks (96 restarts per development seed) and certified comparisons. Select at most two distinct Pareto-leading representations and retain the count-variance reference. Freeze shortlist before C.
