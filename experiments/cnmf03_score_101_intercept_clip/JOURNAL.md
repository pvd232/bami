# CNMF-03 — Isolate intercept removal in representation 101

## Question

Does baseline subtraction, rather than removal of mitochondrial and immediate-early-gene (IEG) covariate effects, explain the improvement from clipping adjusted expression? Complete the clipping factorial by adding the missing intercept-only arm.

## Inputs and provenance

- **Run ID:** `01MA8N9TPD37FKHT3B1BY8X9T5` (consensus, scores, common-target fidelity).
- Fit run: `01MA8N942PQ5EFCFHRG8C4TFGT`, stage `fit_intercept_clip`, artifact `candidates`.
- Coefficient fit: `01MA8FYZ9QFKP7EPF1A9T299AR`, stage `fit_nuisance_coefficients`; its authenticated bytes are reused unchanged.
- Untreated 101 candidate bank: `01MA7S7X3TNGKFYCSGD18ZR8EJ`; score run `01MA83W7JRP9QY9S04CN207AMQ`; fidelity run `01MA8D20HMFEAJF82X4X3GCPV9`.
- Preserve-intercept + clip score run: `01MA8KWW8VN2J3DHX8EAGBTV75`. Remove-intercept + clip score run: `01MA8KNM2M1TWTP4D0GZ9DACEG`.
- Implementation: `33f93f3`. [Immutable fit and score artifact digests](../cnmf_nuisance/worker_b_intercept_clip_receipt.json).

## Methods

With the training-only fitted intercept $\widehat\alpha_g$ and nuisance slope vector $\widehat\beta_g$, the new nonnegative expression is

$$
X^{I}_{ig}=\max(0,Z_{ig}-\widehat\alpha_g).
$$

The full adjustment is $X^{IN}_{ig}=\max(0,Z_{ig}-\widehat\alpha_g-q_i^\top\widehat\beta_g)$. Both treatments use the same coefficient fit. Setting the slopes to zero isolates the intercept effect while preserving the training mean used by the full adjustment. Apply the frozen intercept and training scale to development.

Reuse the twelve seed-9, rank-30 NMF restarts, 500 maximum iterations, zero regularization, original CUDA RNG identity, primary density threshold 0.7214, exact certified Lloyd consensus, and 70% restart coverage. Score common-target development fidelity and the same Dixit state signatures as the earlier arms. No confirmation cells enter the fit or score.

## Results

| Treatment | Programs | Mean consistency | Mean separation | Dixit-11 | Dixit-17 | Dev. RMSE | Dev. nuisance association |
|---|---:|---:|---:|---:|---:|---:|---:|
| Untreated | 23 | 0.820180 | 0.532612 | 0.245623 | 0.237916 | 0.340731 | 0.055151 |
| Nuisance only + clip | 22 | 0.835800 | 0.555599 | 0.234968 | 0.224089 | 0.342287 | 0.030269 |
| Intercept only + clip | 21 | 0.892355 | 0.704073 | 0.261166 | 0.229153 | 0.343620 | 0.052105 |
| Intercept and nuisance + clip | 22 | 0.895237 | 0.714567 | 0.256869 | 0.227805 | 0.344145 | 0.034839 |

Primary-density, covered-cluster population. Consistency, separation, correspondence and fidelity were independently certified; association is descriptive. Intercept-only clipping retains 48.346% of transformed training mass (up to numerical rounding), versus 48.039% for full regression.

## Interpretation

Intercept-only clipping recovers 94.2% of the separation improvement and 96.2% of the consistency improvement achieved by full regression, and yields slightly better biological correspondence on both resolutions. It barely reduces held-out nuisance association. Full adjustment provides a distinct reduction in nuisance association, one additional covered program, and modestly greater separation.

The structural gain therefore appears predominantly associated with the positive above-baseline representation, rather than removal of these two nuisance covariates. Retain both intercept-only and full adjustment as plausible candidates. Independent split-half recovery and confirmation remain outstanding; this is a development result, not a population-level causal claim.

