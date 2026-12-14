# What the K562 control programs capture

**The 19 retained programs reduced reconstruction RMSE by 4.66% relative to nuisance regression alone.** Six appeared in every restart. The result supports using these programs to summarize variation among controls. Prediction of unseen perturbations remains untested.

## Reconstruction on the same cells and genes

The comparison covers 10,462 control cells and 2,000 genes, or 20,924,000 entries. Each score uses the same log-normalized expression matrix. RMSE pools squared errors across all entries before taking the square root. Lower values mean closer reconstruction.

| Fit | Pooled RMSE | Interpretation |
| --- | ---: | --- |
| One mean per gene | 0.36013 | Ignores differences between cells |
| Nuisance regression | 0.35762 | Adjusts for mitochondrial fraction and immediate early gene score |
| Nuisance regression plus 19 consensus programs | **0.34094** | Re-estimates cell weights for recurring programs |
| Nuisance regression plus 30 programs per restart | 0.33579 | Mean of 12 separate joint fits, range 0.33568–0.33587 |

Adding the consensus programs reduced residual mean squared error by 9.11%. The smaller consensus model cost 0.00515 RMSE relative to the average 30-program fit. That difference combines the effects of fewer programs, averaging and the fixed-program refit. The mean of the individual cell RMSEs was 0.33847, a different aggregation from the pooled score above.

The models used the same controls for fitting and evaluation. Extra cell-specific weights allow a more flexible fit. This comparison measures descriptive compression and leaves generalization open.

## Which programs recur?

Of the 30 clusters, one retained cluster appeared in 9 restarts, seven in 10, five in 11 and six in all 12. The median within-cluster cosine across restarts was 0.725. Coverage measures how often a cluster appeared. Cosine measures how similar its members were.

| Program | Restarts | Mean cosine | Selected high-weight genes |
| --- | ---: | ---: | --- |
| 0 | 12/12 | 0.892 | HIST1H4C, HIST1H1E, HIST1H1B |
| 26 | 12/12 | 0.853 | TOP2A, CENPF, TPX2, CCNB1 |
| 11 | 12/12 | 0.817 | DDIT4, TRIB3, ATF4 |
| 23 | 12/12 | 0.780 | HIST1H4C, PCNA, CLSPN, CDC45 |
| 20 | 12/12 | 0.702 | NCL, PRKAR2B, TFRC |
| 19 | 12/12 | 0.680 | APOE, GP1BB, GSTP1 |

Programs 0 and 26 provide the clearest examples of reproducible structure. Histone genes dominate program 0. Program 26 has a pattern consistent with cell-cycle variation. These labels are descriptive. Program 19 illustrates why full coverage alone is weak evidence of a consistent pattern.

The centers of programs 13 and 15 have cosine 0.900, above their respective within-cluster means of 0.693 and 0.689. Several other centers are also close. The number 19 counts retained clusters. Their biological independence remains uncertain.

## Method and checks

[The pipeline](../../scripts/run_pipeline.py) used the baseline variant and seed 9. Counts were scaled to 10,000 per cell and transformed with log1p. [The fit](../../src/bami/data/control_programs.py) removed an intercept and two standardized covariates per gene. Gene-specific offsets then made the residuals nonnegative. The immediate early score used eight available genes. FOS, FOSB, ATF3 and EGR2 were absent from the requested panel's intersection with the data.

Each of 12 NMF restarts fit 30 programs. The solver reached its 500-iteration cap with the mean RMSE above its 0.0001 early-stop target. K-means grouped the 360 unit-length candidates into 30 clusters. The 70% coverage rule required candidates from at least nine distinct restarts. The final refit held retained centers fixed.

[The audit](audit.py) aligns cell and gene IDs, checks nonnegativity, reconstructs expression after reversing the offsets, and independently calculates coverage and between-restart cosine. Recomputed cell RMSEs agreed with saved values to within 0.000000007. See [all 19 programs](control_program_diagnostics.csv) and [the numerical checks](audit.json).

## Reproduce the comparison

Run from the repository root with the locked BAMI environment and read access to the configured cloud workspace.

```bash
uv run --locked python reports/control-programs-2026-12-14/audit.py
```

[Run 01M9T4BSFRVMK5YZMV0935DDT6](../../experiments/bami_preparation/runs/baseline/01M9T4BSFRVMK5YZMV0935DDT6/resolved.yaml) · attempt 1 · [BAMI source](https://github.com/pvd232/bami/commit/32a3e2e0cff254e33f920c52a35e1c4bdb7d6231)

## Transfer timing

The original [ten-stage run](../../experiments/bami_preparation/runs/baseline/01M9T4BSFRVMK5YZMV0935DDT6/resolved.yaml) took 24 minutes 55 seconds through local completion, including about 32 seconds for the control fit. Cloud publication continued independently. All 23 snapshots were confirmed within 57 minutes of launch. A fresh checkout restored the four inputs for the audit from cloud storage and reproduced every reported metric. The first download accounted for most of the time before the next stage began.

A separate check on the same L4 worker fetched the same 10,661,879,995-byte input. The original file's creation-to-last-write interval was 809 seconds. The [revised VIPER adapter](https://github.com/pvd232/viper/commit/973d59807facc5f933a67e7a0ef6db4a3a06398e) took 118 seconds for transfer and 177 seconds including the SHA-256 check. Subsequent capture and observation reused the digest of the unchanged file. Both copies matched SHA-256 `3e5a63a9e892b21029bb55fca4e12517a49aad7af6c14133ca63d12cf68c6cee`.

This one comparison used different start-time measurements and network conditions. It excludes publication and gives no estimate of an end-to-end speedup.
