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

## Evidence for the control-program design

The original single-cell cNMF method provides the reference point. Kotliar et al. factorized variance-scaled expression over variable genes, repeated each rank with random starts, normalized the candidate gene vectors to unit length, filtered isolated vectors, and clustered the rest. They used a gene-wise median for each final program and held those programs fixed to estimate each cell’s usage. BAMI keeps the repeated fits and fixed-program refit. Its input scale, consensus estimate, and rule for retaining a program differ. [Kotliar et al., cNMF methods][cnmf] · [BAMI fit at the reviewed revision][fit]

### Cells, genes and expression values

| BAMI design choice | What the source establishes | Relevance to K562 controls |
|---|---|---|
| Learn programs only from QC-passing, non-targeting cells | Bowness et al. used GeneNMF on control cells in mouse hematopoietic stem and progenitor cell Perturb-seq to identify baseline co-expression programs. Their separate perturbation-response analysis used a different model. | Direct precedent for the control-only question. The cell system, assay and program aggregation differ. [Bowness et al., preprint, NMF methods][bowness] |
| Exclude specified genes, then rank raw counts from controls with Seurat v3 and retain 2,000 genes | Kotliar et al.’s later T-cell study used the same 2,000-gene Seurat v3 selection before cNMF. GeneNMF exposes a gene exclusion list for variable-gene selection. | Direct support for the ranking method and panel size. BAMI chooses the eligible genes: its exclusions include mitochondrial, ribosomal and globin genes, MALAT1, and selected immediate-early and stress genes. This limits which programs the panel can recover. Ota et al. identified a haemoglobin program in K562, illustrating that globin exclusion can remove biological signal in this cell line. [T-cell study][tcat] · [GeneNMF documentation][gnmf] · [BAMI exclusions][exclusions] · [Ota et al.][ota] |
| Fit expression normalized to 10,000 counts per cell and transformed with log1p | Gavish et al. used depth-normalized, log-transformed expression to discover single-cell tumour programs by NMF. They used a different scale, centered each gene, and clipped negative values to zero. | Direct precedent for program discovery on a log scale. BAMI reconstructs adjusted log-expression values, so cell weights have no direct interpretation as fractions of RNA molecules. [Gavish et al., normalization and NMF methods][gavish] |
| Regress each gene on a common set of cell covariates with an intercept before NMF | Seurat implements gene-wise linear regression on cell measurements. The T-cell study corrected technical variables before cNMF using a Harmony-based model and floored negative corrected values at zero. | The sources support the regression operation and the timing separately. BAMI’s ordinary least-squares residuals and the covariates supplied for a given run define which variation remains available to its programs. [Seurat regression][seurat] · [T-cell study][tcat] |
| Add one offset per gene to make its residuals nonnegative | Ivich et al. applied NMF to shifted **pseudobulk deconvolution residuals**. Their released notebook computes one minimum over genes and samples and adds the same scalar to every entry. The T-cell method clips individual negative entries. | Ivich supplies the **global comparator**. Neither method establishes the per-gene floor for single-cell K562 controls. The paired experiment tests that choice. [Ivich et al.][ivich] · [v1.0 analysis notebook][ivich-code] · [T-cell study][tcat] |

### Fitting, consensus and cell weights

| BAMI design choice | What the source establishes | Relevance to K562 controls |
|---|---|---|
| Fit 30 candidate programs per start, with 12 random starts | Ota et al. ran cNMF on genome-wide Replogle K562 Perturb-seq, tested ranks 30, 60, 90 and 120, and selected 60 by reconstruction error and stability. Kotliar et al. demonstrate repeated random starts at fixed rank. | Same cell line and screen family make 30 a defensible candidate. Ota’s broader population and aim differ from the controls-only essentials fit. Rank 30 and the budget of 12 starts remain BAMI settings. [Ota et al., identification of gene programs][ota] · [Kotliar et al.][cnmf] |
| Alternate nonnegative multiplicative updates on GPU under squared reconstruction error, with L1 regularization on gene weights | CSI-GEP used GPU multiplicative updates with Euclidean loss for single-cell program discovery. GeneNMF supports L1 regularization. Its RcppML backend has a factor-scaling convention of its own. | Direct precedent for the solver family and a separate precedent for sparsity. BAMI’s default penalties of 10 on gene weights and zero on cell weights depend on the factor scale. The factor bounds, 500-update budget and RMSE stopping threshold are numerical implementation settings. [CSI-GEP methods][csi] · [GeneNMF][gnmf] · [RcppML factor scaling][rcppml] |
| Normalize each candidate program to unit length, cluster all candidates with K-means, and retain the arithmetic mean of each accepted cluster | Kotliar et al. normalized candidate program vectors and used K-means after a density filter, then took a gene-wise median. Alexandrov et al., whose mutational-signature method inspired cNMF, averaged assigned signatures to form cluster centroids. | The single-cell study supports comparing program directions. The mutational-signature study supplies algorithmic precedent for the mean. BAMI includes all assigned candidates in the mean, so several candidates from one start can influence the centroid. [Kotliar et al.][cnmf] · [Alexandrov et al., clustering step][alexandrov] |
| Retain clusters represented in at least 9 of 12 distinct starts | Distributed CoGAPS also filters weakly supported clusters. Its implementation counts candidate patterns assigned to a cluster after fitting subsets of the data. Kotliar’s nearest-neighbor filter measures distances between candidate programs. | Both are related tests of support. BAMI counts each random start once on the same cells. Even 12/12 coverage can accompany widely dispersed gene vectors. The exact 70% cutoff and distinct-start rule remain BAMI choices. [CoGAPS protocol][cogaps] · [CoGAPS cluster filter][cogaps-code] · [Kotliar et al.][cnmf] |
| Fix retained programs and refit cell weights without an explicit penalty | Kotliar et al. refit nonnegative usage against fixed consensus programs and also report normalized usages and all-gene spectra. | Direct precedent for the refit. BAMI returns unconstrained row sums, gene weights on the selected panel, and per-cell reconstruction RMSE. A cell weight is an amplitude in the adjusted-expression model. [Kotliar et al.][cnmf] · [BAMI refit][refit] |

**Why compare separate GEM groups?** CSI-GEP tested whether gene programs reappeared in independent splits of single-cell data and compared sets of highly weighted genes by Jaccard similarity. Bowness et al. also estimated control-cell programs across assay sublibraries. These precedents support testing whether programs recur when the cells change. Splitting whole 10x GEM groups, matching programs by cosine on the fixed panel, and permuting each gene to measure how much agreement survives with only the gene-wise distributions and floors preserved are design choices of this experiment. [CSI-GEP, Figure 1 and methods][csi] · [Bowness et al.][bowness]

[cnmf]: https://doi.org/10.7554/eLife.43803
[bowness]: https://doi.org/10.64898/2026.08.27.747033
[tcat]: https://doi.org/10.1038/s41592-025-02793-1
[gnmf]: https://search.r-project.org/CRAN/refmans/GeneNMF/html/multiNMF.html
[exclusions]: ../../config/control_gene_exclusions.json
[ota]: https://doi.org/10.1038/s41586-025-09866-3
[gavish]: https://doi.org/10.1038/s41586-023-06130-4
[seurat]: https://satijalab.org/seurat/reference/scaledata
[ivich]: https://doi.org/10.1186/s13059-025-03506-9
[ivich-code]: https://github.com/greenelab/pred_missing_celltypes/blob/ca23ed77ca8c357745e65dd45da8c7ba840a9607/evaluation_experiments/EXP1_eval.ipynb
[csi]: https://doi.org/10.1016/j.xgen.2024.100739
[rcppml]: https://zdebruine.github.io/RcppML/reference/nmf.html
[alexandrov]: https://doi.org/10.1016/j.celrep.2012.12.008
[cogaps]: https://doi.org/10.1038/s41596-023-00892-x
[cogaps-code]: https://github.com/FertigLab/CoGAPS/blob/a1fef26b508c47aaf00613cf45cbebdabafe93e7/R/DistributedCogaps.R#L201-L220
[fit]: https://github.com/pvd232/bami/blob/e92a68d5f3d6c9e5428a77bb052def738f094f36/src/bami/data/control_programs.py#L704
[refit]: https://github.com/pvd232/bami/blob/e92a68d5f3d6c9e5428a77bb052def738f094f36/src/bami/data/control_programs.py#L553
