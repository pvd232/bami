# Linear Double on the K562 training controls

## Inputs and provenance

Run ID: `01MAAYVSTSVEY4X95713QD8RJW`

The preparation run `01MAAXNYN03B5C2BVT5A5ZDE3E` used BAMI `20f84d9` and the local K562 atlas with SHA-256 `3e5a63a9e892b21029bb55fca4e12517a49aad7af6c14133ca63d12cf68c6cee`. The comparison used BAMI `e01dc0c`, VIPER `aac0f5e3` and one NVIDIA L4.

| Producer stage | Training artifact | SHA-256 |
| --- | --- | --- |
| `prepare_cnmf_expression` | `train` | `5c8629ac64841a0d4b91dbc2a4db5ba5d90c8896e9d7ebd52e18306699b70228` |
| `prepare_nuisance` | `train_nuisance` | `af6b061c1e4ba6be7c23d03b2533af926668e9d557b326a390254e6504d7301d` |

## Methods

CellQC retained 310,156 of 310,385 cells. The seed-9 split supplied 8,369 training controls. The comparison used their 2,000 training-selected genes, the original library and variance scaling, and identical cell and gene order. The reference implementation subtracts the fitted intercept and encodes positive residuals and twice the negative magnitudes. The acceptance criterion was zero differing binary32 words across both channels.

For each gene we summed the scaled binary32 inputs exactly by exponent, divided by the number of controls, and compared adjacent binary32 values using rational distances and ties to even. We checked the signed decomposition from [LinearDouble.lean](../../lean/Bami/LinearDouble.lean) for every gene and candidate. The `compare` stage saves the rational terms and fitted coefficients in `terms` and the channel comparisons in `comparison`.

## Results

Metric: mismatch_rate
Stage: compare

| Mean calculation | Changed intercepts | Maximum ULP gap | Changed values out of 33,476,000 | Relative L2 difference |
| --- | ---: | ---: | ---: | ---: |
| CUDA binary32 | 994 | 4 | 7,679,801 | 9.05944e-8 |
| CUDA binary64 rounded to binary32 | 1,135 | 3 | 8,730,045 | 9.37290e-8 |
| Exact rational rounded to binary32 | 1,135 | 3 | 8,730,045 | 9.37290e-8 |

Each candidate changed one residual sign classification. All differing words also differed numerically. The maximum absolute difference in the encoded matrix was 1.90735e-6. The largest absolute contribution from imperfect covariate centering was 3.49614e-10, and the largest from the regression normal equation was 6.43022e-7. These maxima are across genes and can occur at different genes.

The binary64 reduction rounded to the exact binary32 reference on all 2,000 genes. The binary32 reduction missed it on 838. The two matching candidates shared encoded SHA-256 `42cdbd33670f23dfdc67dd470d1d31f986de324fd5f4e9fffccb5588ad24d238`. The production matrix had SHA-256 `344645cab5623ee5397c2a80d14811e283fc5c01f1933cd173091f3b42a5903d`.

## Interpretation and decision

Retain the production regression. Exact arithmetic establishes sufficiency under centering and an optimal fit. The stored coefficients and covariates deviate from those assumptions. Even the correctly rounded means change the inputs to NMF. The comparison stops at the input matrix and leaves the effect on learned programs open.

## Evidence and verification scope

VIPER certified the mismatch fractions from measured counts. Python checked the signed rational identity for every candidate and gene. The CUDA reductions and channel comparisons are empirical measurements.

The original preparation attempt completed all stages. Final verification exhausted host memory while retaining three copies of the local atlas. We recovered the original sealed attempt with the [file-backed VIPER verifier](https://github.com/pvd232/viper/commit/8ebf7297714be0f9d8a056eb5be9883a34f28e86) and published it after verification. The revised preparation graph uses a single atlas producer. The measured comparison consumes the recovered training artifacts.
