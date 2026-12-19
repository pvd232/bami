# Fixed-consensus refit of the clipped K562 control expression

19 December 2026

## Question and hypothesis

Question: Can we materialize the winning remove-intercept/clip arm as a complete control-program artifact for downstream analysis, while preserving its archived candidate membership?

## Inputs and provenance

Run ID: `01MA776QAHRVQFDN6PG45V46CC`

[Resolved producing run](runs/baseline/01MA776QAHRVQFDN6PG45V46CC/resolved.yaml).

- Candidate input: `candidates`, from stage `fit_remove_intercept_clip` in run `01MA6FWJRNNB73PBVV64BGYM6B` of the paired control-preprocessing factorial experiment. The [stage specification](runs/baseline/01MA776QAHRVQFDN6PG45V46CC/stages/refit_clipped_control_programs/spec.yaml) binds its immutable artifact pointer. Source resolved-run SHA-256: `63b79573875ac27c3672b5cd2ec45210d4ccaab957b9ab1b6874060a2ccad8f4`.
- Pinned external input: `control_expression.npz`, SHA-256 `fedcb553c21fef4fd3e14f48425fd16eadaad353c6437b24d625fb1249d4926a`.
- Pinned external input: `control_nuisance_variables.npz`, SHA-256 `dc525d1a378147b310ca1b109be0cf11584540cbd9312cd95868a3c7796884b4`.
- Executed BAMI commit: `d3975a6e7839282013b49760afd4f7941719258a`; VIPER runtime: `e3d9d7b6369cd405499fb70f8cbedf61b17cc168`.
- Output: `control_programs` from stage `refit_clipped_control_programs`. SHA-256: `d6ec3b39a58dbac7036aae45d3f2633249416a95a9f077946a50b40fa3d11128`. [Exact published run reference](run-reference.json).

## Comparison and methods

The [implementation](../../src/bami/data/refit_control_programs.py) preserves the archived candidate vectors and cluster assignments, reconstructs retained cluster centers, then refits the control-cell usage matrix. The original control fit remains a separate artifact.

Let $i\in\{1,\ldots,N\}$ index the $N=10{,}462$ ordered control cells, $j\in\{1,\ldots,G\}$ index the $G=2{,}000$ ordered control-panel genes, $r\in\{0,\ldots,11\}$ index the 12 independent NMF restarts, $k\in\{0,\ldots,29\}$ index candidates within restart $r$, and $c\in\{0,\ldots,29\}$ index K-means cluster labels. Let $P_{rkj}\geq 0$ denote the archived normalized candidate gene weight, and $S_{rk}$ its archived cluster assignment. Define

$$
M_c=\{(r,k):S_{rk}=c\},\qquad
\rho_c=\frac{1}{12}\sum_{r=0}^{11}\mathbf{1}\{\exists k:S_{rk}=c\}.
$$

Retain $C=\{c:\rho_c\geq 0.7\}$, ordered as $c_1<\cdots<c_{25}$. For $a\in\{1,\ldots,25\}$ and $j\in\{1,\ldots,G\}$, reconstruct the gene weights by averaging every assigned candidate vector:

$$
H_{aj}=\frac{1}{|M_{c_a}|}\sum_{(r,k)\in M_{c_a}}P_{rkj}.
$$

Accumulate the means in binary64 and store them in binary32. This recovers the arithmetic centroids of the archived partition, with potentially different last-bit values from the original K-means routine's binary32 accumulation. Coverage counts distinct restarts; centroid construction counts all member candidates.

Let $Y\in\mathbb{R}_{\geq 0}^{N\times G}$ denote the normalized expression for the same ordered cells and genes. Let $D\in\mathbb{R}^{N\times 3}$ contain the intercept and two standardized nuisance covariates; let $B\in\mathbb{R}^{3\times G}$ be the least-squares coefficients fitted to $Y$ against $D$. Define the clipped expression matrix by

$$
V_{ij}=\max(0,Y_{ij}-(DB)_{ij}).
$$

Hold $H\in\mathbb{R}_{\geq 0}^{25\times G}$ fixed. Fit $W\in\mathbb{R}_{\geq 0}^{N\times 25}$ by 500 multiplicative updates, starting each entry at 0.1, using the cached products $VH^{\mathsf T}$ and $HH^{\mathsf T}$, no explicit weight regularization, denominator stabilizer $10^{-9}$, and weight bounds $[10^{-9},10^4]$. The fitting objective is reconstruction of $V$ by $WH$. For each cell, save the root-mean-square residual against $V$.

## Output and verification

The saved archive contains the reconstructed $H$ (25 by 2,000), fitted $W$ (10,462 by 25), ordered gene and cell IDs, original candidates and assignments, coverage, retained cluster IDs, regression coefficients, and per-cell reconstruction RMSE. Program and cell usage entries are finite and nonnegative. The retained cluster IDs are 0, 1, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 22, 23, 24, 25, 26, 29. The GPU publication completed, and an independent CPU VM resolved the exact cloud run reference, read the archive, and reproduced the output digest and matrix dimensions.

Retrieve the artifact from a BAMI workspace with VIPER configured for the project:

```python
from pathlib import Path
from viper import artifact
from viper.references import RunFile

ref = RunFile.model_validate_json(
    Path("experiments/refit_clipped_control_programs_01ma776qahrvqfdn6pg45v46cc/run-reference.json").read_text()
)
programs = artifact(ref, "control_programs", stage="refit_clipped_control_programs")
```

## Interpretation and decision

Use the 25-program archive as the materialized candidate for downstream clipped-control modeling. The new weights are jointly refitted; gene weights from discarded clusters receive no explicit redistribution. Clipping loses negative residual information, so the reconstruction RMSE describes clipped expression, and reversing the saved regression alone cannot recover that lost signal. This refit materializes a prior experimental result; it supplies no new comparative biological outcome.
