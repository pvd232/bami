# CNMF-02 — Expression representation factorial

## Question and hypothesis

Which expression representation gives reproducible and biologically useful additive programs on non-targeting K562 controls? Library normalization and log1p may suppress library-size effects, while inverse-variance weighting may favor weaker coordinated programs. Their interactions are an empirical question. Compare all eight combinations instead of selecting one transformation by convention.

## Inputs and provenance

- Raw atlas: pinned Figshare file 35773219, 10,661,879,995 bytes, SHA-256 `3e5a63a9e892b21029bb55fca4e12517a49aad7af6c14133ca63d12cf68c6cee`. The historical run `01M9RS7EBNXHJSX25YY7920C0Z` failed. Recover the byte-identical object from `gs://bami-viper-495543090294/viper/pvd232/bami_fresh_20261214/blobs/3e5a63a9e892b21029bb55fca4e12517a49aad7af6c14133ca63d12cf68c6cee#1797614573359966`; verify SHA-256 and declare the local file `inputs/cnmf02-atlas.h5ad` as a VIPER external input. Preparation verifies the byte count and digest before opening the atlas. This recovers the source content without claiming a recovered historical producer run.
- Gene exclusion configurations: `config/control_gene_exclusions.json` and `config/immediate_early_genes.json`, declared VIPER inputs.
- Producing runs: pending. Record each authenticated preparation, fit, score and split-recovery run here after publication.
- Independent Dixit reference reconstructions: 11-state run `01MA7AFZMWRN2XCRRJFTGAY93B` and 17-state run `01MA7AD38XZQHRKPRT6W1XTSP1`.

## Methods

Let $i$ index a cell, $j$ a selected gene, and $C_{ij}$ the raw count. Full-atlas library size $L_i$ precedes gene restriction. Assign disjoint cells by SHA-256 ordering of unique cell IDs and seed 9, with 80% training, 10% development and 10% confirmation. Estimate five-MAD QC bounds among training controls and select 2,000 Seurat v3 variable genes among QC-passing training controls, applying the existing biological exclusion lists. Hold the ordered gene panel fixed across arms. Cell-level partitions do not establish independent biological batch replication.

Define binary factors $l,g,s$ for library normalization, log1p and variance scaling. Set $B_{ij}=10^4 C_{ij}/L_i$ when $l=1$, otherwise $C_{ij}$. Set $Y_{ij}=\ln(1+B_{ij})$ when $g=1$, otherwise $B_{ij}$. Define

$$
\sigma_j^2=\frac{1}{n}\sum_{i=1}^n (Y_{ij}-\overline Y_j)^2.
$$

Use $X_{ij}=Y_{ij}/\sigma_j$ when $s=1$, otherwise $Y_{ij}$. Estimate population SD in binary64 and transform in binary32 without subtracting the mean. Invalid SD triggers an explicit failure; retain the common panel. Each arm uses identical CUDA initial RNG identity, 12 independent 30-component NMF restarts, 500 maximum updates, zero penalties and unchanged solver bounds. Record every candidate, original axes, factor normalization, error and saturation. Transfer each training panel once to CUDA; reuse the disposable count buffer for in-place transformation, retain binary64 SD accumulation, and keep the existing GPU NMF solver and update sequence unchanged.

## Planned scoring and scientific decisions

Use primary density cutoff 0.7214 and unfiltered conditions carried forward from CNMF-01, ten independently certified GPU Lloyd initializations, both all-cluster and 70%-restart-coverage populations. Report true cosine separation, consistency, positive/negative/uncertain signs, coverage and count. Grade both Dixit reference resolutions on the common ordered Ensembl intersection. Estimate seven exact interval factorial contrasts for each endpoint. Screen 32 predeclared complementary restart-half splits and assess held-out normalized-log reconstruction with a fixed training-only ridge decoder; reserve confirmation for frozen finalists.

Selection uses the Pareto shortlist from the [campaign protocol](../cnmf_ablation/JOURNAL.md) and [contract](../../contracts/cnmf-ablation.md). Input-space RMSE is descriptive across representations with differing scales. No further nuisance or penalty refinements before the representation screen.

## Execution

`scripts/cnmf_representation.py` declares the VIPER preparation and eight independent fit runs. Candidate banks publish before any downstream score. Resume an interrupted sweep using its external receipt directory. A new source revision is committed and pushed before each new launch.

## Results

Pending execution.
