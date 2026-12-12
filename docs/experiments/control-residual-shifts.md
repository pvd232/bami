# Do gene-specific residual floors improve control-program reproducibility?

**Hypothesis.** Among QC-passing, non-targeting K562 cells, shifting each gene by its own residual minimum yields more reproducible gene programs across independent GEM groups than shifting every gene by the matrix-wide minimum. One extreme cell can set the global floor for every gene. A gene-specific floor confines that effect to one gene, but that gene's minimum may itself vary substantially between groups.

## Paired comparison

Use the existing ordered 2,000-gene control panel and depth-normalized, log1p control expression. The comparison is conditional on that fixed panel. Join GEM group and nuisance measurements by cell ID, verify complete one-to-one alignment, and record the covariate names and source artifacts. A GEM group is the unit of splitting.

1. Make ten complementary half-splits using seeds 0–9. Sort GEM groups by number of eligible controls, breaking ties by group ID. Pair adjacent groups and randomly assign one member of each pair to each half. For an odd group count, assign the leftover group to the half with fewer cells. Save group membership and cell counts for each split.
2. Within each half, fit BAMI's gene-wise regression with an intercept and the same covariate specification. Compute residuals once and give both arms the identical residual matrix. Estimate every minimum within its own half.
3. Fit both shift rules using the [BAMI fitting procedure](../../src/bami/data/control_programs.py). Fix the input rank at 30, with 12 restarts and the existing 70% restart-coverage rule. Pair the Torch and K-means seeds across arms within a half and use independent seeds across halves. Hold every other fitting parameter fixed and record the resolved configuration.
4. Repeat the comparison on a negative control. Independently permute the cell order of each residual gene column within each half, sharing the permuted matrix between arms. This preserves each gene's minimum and distribution while breaking the alignment of its expression with other genes in the same cell.

| Arm | Offset added to residuals |
|---|---|
| Per-gene floor (current BAMI) | For gene $g$, add $b_g=\max(0,-\min_i R_{ig})$ to every cell. |
| Global floor | Add $b=\max(0,-\min_{i,g}R_{ig})$ to every entry. |

**Arithmetic check before fitting.** In an intercept-only fit, $R_{ig}=x_{ig}-\bar x_g$. The per-gene arm must recover $x_{ig}-\min_i x_{ig}$ to floating-point tolerance. For a gene observed at zero in any control in that half, this recovers its original normalized expression. For the full regression, both arms must produce nonnegative inputs and preserve within-gene differences between cells.

## Scoring and interpretation

**Primary outcome.** For each arm and split, compute the cosine similarities between retained program vectors from opposite halves on the common gene axis. Find the one-to-one assignment maximizing total similarity. Divide the matched sum by 30, so a missing program contributes zero. If coverage filtering retains zero programs in either half, record that outcome and score the pair zero. A numerical or data error is a failed fit and must be resolved before interpreting the comparison.

Report the per-split difference in score (per-gene minus global), its median, and the number of splits favoring each arm. Report retained counts and mean cosine over matched pairs alongside the primary score. These show whether a gain came from recovering more programs or from closer agreement between the programs both halves recovered.

**Baseline check.** Calculate the same paired difference for the permuted matrices. The hypothesis gains support if the observed median difference is positive, a majority of the observed splits favor the per-gene arm, and the median observed-minus-permuted difference is positive. A zero or negative observed median leaves the predicted advantage unsupported. A similar advantage after shuffling is consistent with a reproducible floor driving the score. Because the splits overlap, interpret the win count descriptively.

**Sensitivity to extreme cells.** For each gene, record both halves' offsets and the GEM group supplying each minimum. Scale the absolute offset difference by the pooled within-half residual standard deviation, omitting zero-variance genes from this diagnostic. For each program in the per-gene arm, summarize that difference over its 50 highest-weight genes. Compare it with the program's matched cosine (zero for an unmatched program). Concentration of large floor changes among poorly matched programs would support the extreme-cell explanation.

Save the split assignments, factorization seeds, offsets, matched program IDs and scores with the experiment record. The conclusion concerns recovery of baseline programs in K562 controls. Perturbation prediction accuracy is a separate outcome.
