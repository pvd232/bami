# CNMF-03c: detection versus expression magnitude

## Question

The earlier exploratory sweep found its strongest Dixit correspondence when
negative linear intercept residuals received twice the weight of positive
residuals. In that screen, zeros contributed about 86% of negative residual mass.
Determine whether the improvement arises from detection/absence patterns,
depth-calibrated detection, or suppression among detected genes.

## Inputs and provenance

Reuse the previously verified 101 training panel and development partition
(pinned SHA-256 values in `cnmf_nuisance.py`), gene order, coefficient bank
(`2a0d6dcd7eda44308ad4c135e7388594b8bc4a848c626f18150e1edb124092d9`),
Dixit reference signatures, and seed 9. Confirmation remains sealed. The launcher
records a separate VIPER producing run ID, manifest and candidate digest per arm.

## Methods

Let $C_{ig}$ be counts, $L_i$ full-library counts, and
$A_{ig}=1[C_{ig}>0]$. Freeze training frequency $f_g$ and count rate
$\lambda_g=\sum_i C_{ig}/\sum_i L_i$. Let $\mu_{ig}=L_i\lambda_g$.
For Poisson and NB10, zero probabilities are respectively
$e^{-\mu}$ and $(1+\mu/10)^{-10}$; use the resulting detection probability $p$.
Pearson detection residuals are $(A-p)/\sqrt{p(1-p)}$, with probability
bounded to $[10^{-8},1-10^{-8}]$ and residuals bounded to $[-10,10]$.
The NB10 count residual is $(C-\mu)/\sqrt{\mu+\mu^2/10}$.
All signed encodings concatenate positive and negative magnitudes.

| Arm | Factor input |
| --- | --- |
| detection | Binary detection |
| detection_scaled_guarded | Divide detection by training Bernoulli SD; use unit scale at zero variance |
| detection_centered | Signed training-frequency-centered detection |
| detection_poisson | Signed depth-calibrated Poisson Bernoulli residual |
| detection_nb10 | Signed depth-calibrated NB10 Bernoulli residual |
| linear_zero | Positive linear intercept residual plus negative zero-count residual |
| linear_detected | Positive linear intercept residual plus negative detected residual |
| nb10_zero | Positive NB10 residual plus negative zero-count residual |
| nb10_detected | Positive NB10 residual plus negative detected residual |
| linear_double | Positive linear residual plus doubled negative residual; verify prior exploratory leader |
| nb10_full | Both NB10 residual channels; matched comparator |

Use $R=12$, $K=30$, 500 updates, zero penalties and frozen seed. Fit first, then
use the shared exact candidate-density, K-means, signed biological and internal
score implementation. Measure normalized-log development RMSE with the original
training-only ridge decoder and independently certified squared residual sum.
Record retained program counts, consistency, separation, both reference grades,
and transformed coordinate mass relative to 101. Mass ratios across residual,
binary and expression units describe numerical weighting, rather than conserved
molecule mass.

## Decision rule

Prioritize independent biological correspondence; compare both references and
report consistency, separation, fidelity and mass alongside it. Selection here
is exploratory and requires independent confirmation and biological enrichment.
The NB10 detection probability uses a fixed count rate from the Poisson estimator;
it is a calibrated sensitivity model rather than a fitted NB maximum-likelihood model.



## Numerical amendment before biological scoring

The first unguarded variance-scaled detection bank (run
`01MA8W62MWD0DAM9BRC482NHDT`) divided constant detection columns by
a tiny variance floor, producing 19,674,748.508% of 101 coordinate mass.
Preserve that verified bank as a numerical failure receipt and exclude it from
biological selection. The guarded bank uses a unit divisor for exactly constant
training genes, preserving the feature axis and leaving all other divisors
unchanged. The doubled negative channel is decoded for the biological endpoint
using exact integer ranks of $2H_+-H_-$, equivalent to dividing its negative
channel by two. Also report the fitted-weight projection as a sensitivity check.
The projected internal geometry retains the fitted channel weight.
