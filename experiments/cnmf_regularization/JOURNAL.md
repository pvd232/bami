# Program regularization and factor-scale sensitivity

**19 December 2026 · Proposed CNMF-04 development experiment.** [Campaign](../cnmf_ablation/JOURNAL.md) · [Execution tranches](../cnmf_ablation/EXECUTION_PLAN.md) · [Contract](../../contracts/cnmf-ablation.md#cnmf-04--program-regularization).

## Question and hypothesis

Does the existing L1 penalty on gene-program weights improve independent recovery, and does it depend on the representation scale or numerical factor bounds? A lower penalty may recover weak programs; a higher one may encourage sparse weights or amplify scale/bound effects.

## Inputs and provenance

Pending finalist preprocessing artifacts from CNMF-03 and each matching zero-penalty candidate bank, common ordered axes, split, training statistics, seed and fixed consensus policy. Record exact run IDs, source stages, content digests, resolved solver configuration and revisions.

## Formal methodology

Let $n$ denote the training-cell count, $p$ the panel size and $K$ candidate programs per restart. For $X\in\mathbb{R}_{\ge0}^{n\times p}$, $W\in\mathbb{R}_{\ge0}^{n\times K}$ (cell usages) and $H\in\mathbb{R}_{\ge0}^{K\times p}$ (program gene weights), compare program penalty $\lambda=\lambda_H\in\{0,1,10\}$, cell-weight penalty $\lambda_W=0$ and L1 fraction one. The nominal joint objective is

```math
J_\lambda(W,H)=\frac12\|X-WH\|_F^2+\lambda\|H\|_1,
```

where $\|H\|_1$ is the entrywise L1 sum over program and gene coordinates. For $t>0$, $(tW)(H/t)=WH$ and $\|H/t\|_1=\|H\|_1/t$. Thus positive rescaling leaves reconstruction invariant and changes the H penalty; the actual bounded iterative update, finite budget and numerical saturation matter. Record the configured penalty application, objective components, raw factor norms and saturation before candidate normalization, convergence, native reconstruction and common stability/recovery/fidelity endpoints. Compare λ only within a representation; report differences across scale descriptively.

## Execution and certified evidence

Proposed stages: two new `fit_penalty_<lambda>` builds per finalist plus the declared zero-penalty artifact, `measure_nmf_objective` and `compare_regularization` diagnostics. Keep original NMF arithmetic/stop policy. Certify finite decoded objective components, rescaling identity and conditional penalty change, with explicit numerical correspondence to the raw arrays. Verify the actual configured update and bound statistics. Check zero penalty, positive rescale and bound saturation.

## Results and interpretation

Pending 2 additional banks per finalist (24–48 restarts). Prefer a clear recovery/fidelity gain without unacceptable coverage loss; retain a documented tradeoff if no arm dominates.
