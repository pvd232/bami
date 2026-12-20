# CNMF-03b — Intercept threshold sweep (Worker A)

## Question

Does clipping expression above a fraction of the fitted gene-specific background
improve gene-program identifiability while preserving biological correspondence
and held-out reconstruction fidelity?

## Frozen design

For training and development cell $i$ and selected gene $g$, use the unchanged
101 representation $Z$ and the training-only intercept $\\widehat{\\alpha}_g$.

$$
X_{ig}^{(\\tau)}=\\max(0,Z_{ig}-\\tau\\widehat{\\alpha}_g),
\\qquad \\tau\\in\\{0,0.5,1,1.5,2\\}.
$$

Fit only $\\tau=0.5,1.5,2$ using seed 9, 12 restarts, rank 30, 500 maximum
updates, zero regularization and the authenticated paired CUDA initialization.
The two nuisance slopes are excluded. The original ordered cell and gene
axes remain fixed; use the frozen training intercept and variance scaling for
development. Record empty coordinates and full support inventories.

## Inputs and provenance

| Evidence | Producing run | Stage / output |
| --- | --- | --- |
| Expression partitions | 01MA7P03RK5FPE1M9Z4K2KJFGT | prepare_cnmf_expression / train, development |
| Untreated 101 bank | 01MA7S7X3TNGKFYCSGD18ZR8EJ | fit_representation / candidates |
| Untreated grading | 01MA83W7JRP9QY9S04CN207AMQ | shared scores |
| Untreated fidelity | 01MA8D20HMFEAJF82X4X3GCPV9 | common-target fidelity |
| Training coefficients | 01MA8FYZ9QFKP7EPF1A9T299AR | fit_nuisance_coefficients / coefficients |
| Nuisance covariates | 01MA82MNJPMGQCTA67Y18E77E1 | prepare_nuisance / train_nuisance; prepare_development_nuisance / development_nuisance |
| Intercept-only bank | 01MA8N942PQ5EFCFHRG8C4TFGT | fit_intercept_clip / candidates |
| Intercept-only grading | 01MA8N9TPD37FKHT3B1BY8X9T5 | score_shared_bank / scores; score_adjusted_fidelity / fidelity |
| Full-adjustment grading | 01MA8KNM2M1TWTP4D0GZ9DACEG | shared scores and fidelity |

The [source receipt](../cnmf_nuisance/worker_b_receipts.json) fixes upstream
artifact digests. The [intercept-only receipt](../cnmf_nuisance/worker_b_intercept_clip_receipt.json)
identifies the corresponding baseline.

## Grading and decision

Use both the frozen primary density cutoff (0.7214, strict) and unfiltered
sensitivity, with all-cluster and at least 70% restart-coverage populations.
Reuse shared exact GPU K-means, cosine scores, both Dixit reference
resolutions and Welch-t sensitivity, and certified common-target development
RMSE. Record descriptive nuisance association, retained mass, sparsity and
positive-to-zero/support inventories. Compare the threshold trajectory against
untreated, intercept-only and full adjustment; evaluate independent split-half
recovery of leading arms on the common 32 complementary pairs after grading.
The confirmation partition remains sealed. Defer selection until the six
CNMF-03b arms and the agreed sensitivity and recovery checks are available.

## Execution

```bash
VIPER_PROGRESS=1 python -u -m scripts.cnmf_threshold --receipts receipts/cnmf03b-a
```

The launcher persists each fit receipt before grading, and resumes from the
recorded bank rather than repeating a completed fit.
