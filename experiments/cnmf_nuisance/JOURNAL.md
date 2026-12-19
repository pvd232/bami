# Nuisance regression and nonnegative transformation

**19 December 2026 · Proposed CNMF-03 development experiment.** [Campaign](../cnmf_ablation/JOURNAL.md) · [Execution tranches](../cnmf_ablation/EXECUTION_PLAN.md) · [Contract](../../contracts/cnmf-ablation.md#cnmf-03--nuisance-regression-and-nonnegative-transformation).

## Question and hypothesis

Do mitochondrial/IEG adjustment and the choice of nonnegative projection improve distinguishability while preserving useful biological variation? The historical full-control pilot favors remove-intercept/clip, but omitted untreated and used a different screening population. Test the effect conditional on each selected input representation.

## Inputs and provenance

Pending CNMF-02 finalist matrix and untreated candidate bank, CNMF-00 split, training nuisance measurements, gene axis, seeds, and frozen clustering policy. Every new arm binds the same coefficient artifact, fit config and seed within its representation. Record run IDs and exact selectors, digest and revisions.

## Formal methodology

Let Z be the training representation, Q the two training-standardized nuisance columns, and D=[1,Q]. Fit B=(DᵀD)^+DᵀZ with the actual declared pseudoinverse tolerance; write B₀ for the intercept row and B_Q for remaining rows. Compare untreated X=Z alongside four adjusted arms:

| Intercept | Adjusted A | Nonnegative map |
|---|---|---|
| Remove | Z−1B₀−QB_Q | Shift or clip |
| Preserve | Z−QB_Q | Shift or clip |

For training gene j, shift uses A_ij+max(0,−min_i A_ij); clip uses max(0,A_ij). The preserve/remove difference equals 1B₀ before the nonlinear maps. Clipping changes negative coordinates to zero; shifting preserves within-gene differences and changes gene offsets. Freeze training coefficients and offsets for later cells. For out-of-support negative held-out shifted entries, apply a final zero projection and separately record count and mass. Distinct hypotheses: regression vs untreated, intercept main effect, nonnegative-map main effect and interaction. Per-gene negative count/mass, means and nuisance association contextualize separation, split recovery, retained programs and common-target fidelity.

## Execution and certified evidence

Proposed stages: `fit_nuisance_coefficients`, four `transform_<intercept>_<projection>` builds and corresponding candidate fits per finalist, `compare_nuisance_transforms`; declare the untreated artifact input instead of refitting it. Keep both penalties zero. Prove the algebraic relations and projection properties; numerical correspondence for pseudoinverse, centering and rank deficiency requires explicit tolerances and residual checks. Verify all axes, shared coefficient and seed identities, clipping counts/mass and held-out offset policy. Preserve failed arms.

## Results and interpretation

Pending 4 new banks per finalist; 48–96 restarts. Compare each adjusted arm directly to untreated. If nuisance removal improves stability but degrades common-target fidelity or biological markers, carry competing pipelines forward rather than silently choose a single score.
