# CNMF-03 — Nuisance regression and nonnegative transformation

**Status: planned, awaiting the CNMF-02 representation shortlist.** This journal records the execution protocol before treatment outcomes are available. [Contract](../../contracts/cnmf-ablation.md#cnmf-03--nuisance-regression-and-nonnegative-transformation) · [Common protocol](../cnmf_ablation/JOURNAL.md) · [CNMF-02](../cnmf_representation/JOURNAL.md).

## Question and hypotheses

Does subtracting mitochondrial and immediate-early-gene (IEG) variation improve program reproducibility and biological correspondence, or remove useful expression structure? Does the benefit of clipping rather than minimum shifting depend on the upstream expression representation?

The historical paired pilot favors removing the intercept and clipping. It leaves open whether regression improves upon untreated expression and whether the effect generalizes to the new train/development split or every expression representation. The five-arm block explicitly tests both questions. Carry primary density filtering and unfiltered candidates forward as two consensus policies, applied to each candidate bank after fitting.

## Inputs and provenance

- Shared CNMF-02 preparation: run `01MA7P03RK5FPE1M9Z4K2KJFGT`, stage `prepare_cnmf_expression`, outputs `train`, `development`, `confirmation`, `manifest`. Authenticate the actual artifacts before launch; use the frozen ordered cell/gene axes and existing seed-9 split. The held-out confirmation population remains sealed.
- [CNMF-02 fit inventory and protocol at f469fe4](https://github.com/pvd232/bami/blob/f469fe4107a45a9c0c449eb55e9dc411057ced75/experiments/cnmf_representation/JOURNAL.md) records eight successful fit manifests; the producing stage is `fit_representation`, output `candidates`. Record the two selected representation IDs (library normalization, log1p, variance scaling), exact fit runs and authenticated digests before executing. The final shortlist depends on CNMF-02 scoring, recovery and fidelity; the historical density comparison alone cannot choose these representation IDs.
- Historical four-arm pilot: run `01MA6FWJRNNB73PBVV64BGYM6B`; certified external grading run `01MA80058R324N20M2Q4G6NPYV`, stage `grade_historical_banks`, artifact `grade`, SHA-256 `8b5fc81f83fa47a5fa9c59942332b03357e161b44324f381b69742cb66e0d4f5`. [Grade journal](https://github.com/pvd232/bami/blob/79d171ed1772ae9936281fad033ece48ac3a5414/experiments/cnmf_historical_dixit_grade/JOURNAL.md). On the historical covered population, remove-intercept/clip scores 0.255349 and 0.236021 against 11 and 17 states; remove-intercept/shift scores 0.160786 and 0.155550. These are exploratory prior observations, rather than CNMF-03 outcomes.
- External state signatures: `01MA7AFZMWRN2XCRRJFTGAY93B` (11 states) and `01MA7AD38XZQHRKPRT6W1XTSP1` (17 states), stage `reconstruct_dixit_gene_states`, artifact `state_signatures`.
- Nuisance inputs: derive the two raw per-cell measurements using the existing [nuisance definitions](../../src/bami/data/control_nuisance.py) on the shared atlas and frozen IEG configuration. Match exact cell identities; calculate mitochondrial fraction and mean normalized-log IEG expression consistently for every representation. Fit centering and scaling using training controls alone, persist the raw and standardized axes and apply those same statistics to development. A zero or invalid SD fails explicitly.
- New producing run IDs, stage names, artifact digests, commit, dependency revision and verifier identity: record as each verified run becomes available.

## Methods

### A. Paired preprocessing block

Let $b$ index a selected CNMF-02 representation; $n$ be its training-cell count and $p=2000$ the common gene count. Let $`Z^{(b)}\in\mathbb{R}_{\geq0}^{n\times p}`$ be the actual untreated expression matrix. The indices $i\in\{1,\ldots,n\}$ and $j\in\{1,\ldots,p\}$ denote ordered cells and genes respectively. Let $Q\in\mathbb{R}^{n\times 2}$ contain the two training-standardized nuisance measurements. Use one coefficient fit for each representation:

$$
D=[\mathbf{1}_n,Q],\qquad
B^{(b)}=(D^\top D)^+D^\top Z^{(b)}
\in\mathbb{R}^{3\times p}.
$$

Here $`\mathbf{1}_n`$ is an $n$-vector of ones, superscript $+$ denotes the Moore–Penrose pseudoinverse, and coefficient row $`B^{(b)}_0`$ is the intercept while $`B^{(b)}_Q`$ comprises the two nuisance rows. Preserve the existing GPU implementation, including Gram pseudoinverse absolute tolerance zero and relative tolerance $`3\epsilon_{\mathrm{dtype}}`$; record the actual dtype and numerical residuals. Compute both adjusted matrices from the same stored coefficients:

$$
\begin{aligned}
A^{(b,\mathrm{remove})}&=Z^{(b)}-\mathbf{1}_nB^{(b)}_0-QB^{(b)}_Q,\\
A^{(b,\mathrm{preserve})}&=Z^{(b)}-QB^{(b)}_Q.
\end{aligned}
$$

For either intercept policy $a\in\{\mathrm{remove},\mathrm{preserve}\}$, define the training offset and transformations:

$$
\begin{aligned}
o^{(b,a)}_j&=\max(0,-\min_{1\leq i\leq n} A^{(b,a)}_{ij}),\\
X^{(b,a,\mathrm{shift})}_{ij}&=A^{(b,a)}_{ij}+o^{(b,a)}_j,\\
X^{(b,a,\mathrm{clip})}_{ij}&=\max(0,A^{(b,a)}_{ij}).
\end{aligned}
$$

The untreated arm is $X^{(b,\mathrm{untreated})}=Z^{(b)}$. Run every row of the following table per chosen representation. The same coefficients, training data, gene panel, RNG initialization, rank and solver settings define each four-arm adjusted block.

| Treatment | Intercept | Nonnegative transformation | Joint NMF fits per representation |
|---|---|---|---:|
| Untreated | No regression | Identity | 0 new: reuse CNMF-02 |
| Remove + shift | Removed | Training minimum shift | 12 |
| Remove + clip | Removed | Zero projection | 12 |
| Preserve + shift | Preserved | Training minimum shift | 12 |
| Preserve + clip | Preserved | Zero projection | 12 |

The exact algebra gives $`A^{(b,\mathrm{preserve})}=A^{(b,\mathrm{remove})}+\mathbf{1}_n B^{(b)}_0`$. Minimum shifting preserves within-gene differences between cells. Clipping may collapse those differences when values fall below zero. For development, apply the training fit and stored offsets without re-estimation; if shifting leaves negative values outside the training range, apply a final zero projection and report its incremental mass and affected count separately. Never use confirmation outcomes for selection.

### B. NMF and consensus

Hold the CNMF-02 solver fixed: 12 restarts, 30 programs per restart, 500 maximum updates, identical paired CUDA initial RNG identities, existing bounds, zero regularization. Retain resident expression and factor buffers on GPU as far as permitted by the existing numerical sequence; transfer shared arrays once per block where practical. Archive per-restart objectives, iterations, saturation, normalized candidates, original factors and original occurrence identities. Reuse untouched CNMF-02 banks only after matching all input and fit identities.

Each newly fitted candidate bank serves both consensus variants:

| Policy | Candidate density | Restart coverage |
|---|---|---|
| Primary | Frozen strict cutoff 0.7214 | Report all clusters and clusters meeting 70% coverage |
| Unfiltered | Keep all candidate occurrences | Same populations |

Use the existing exact GPU Lloyd clustering and ten certified initializations, stable candidate IDs, and the same selection of minimum inertia. If an arm fails an eligibility check, preserve its failed or undefined status. Candidate density can change the cluster population, so the two consensus variants require separate clustering, while sharing the expensive NMF fit.

### C. Endpoints and contrasts

Before/after regression and projection, report the negative-entry fraction and negative mass relative to the untreated total. For an adjusted matrix $A$ of shape $n\times p$ and its corresponding $Z$ with positive total expression,

$$
f_-(A)=\frac{1}{np}\sum_{i=1}^n\sum_{j=1}^p\mathbf{1}[A_{ij}<0],
\qquad
m_-(A;Z)=\frac{\sum_{i=1}^n\sum_{j=1}^p\max(0,-A_{ij})}
{\sum_{i=1}^n\sum_{j=1}^p Z_{ij}} .
$$

Report negative counts, conditional magnitude among negative entries (undefined if the count is zero), shift offsets and mass, per-gene means, and residual association with each nuisance variable. Use the same association definition (Pearson correlation of each nonconstant gene column with each nonconstant nuisance column; mean absolute correlation across the eligible pairs), and give its eligible denominator separately for each arm. Compare on both training and development controls.

For every bank and density policy apply the CNMF-02 metrics:

- Complete true-cosine separation, consistency, sign counts, distinct-restart coverage and retained program counts; include actual comparison inventories.
- Matched split-half recovery on the common 32 predeclared complementary partitions, including unmatched-zero recovery and counts; all 462 only for finalists.
- Positive one-to-one Dixit correspondence on both reference resolutions, including common Ensembl gene counts, primary mean-z-difference signature and Welch-t sensitivity. Keep the two reference resolutions as sensitivity analyses of one study.
- Common-target development normalized-log reconstruction, using fixed-basis nonnegative usage and the same frozen training-only ridge decoder policy as CNMF-02. Native-scale RMSE is descriptive. A missing common-target endpoint blocks a full fidelity-based selection claim.

For each scalar endpoint $m$ at fixed representation and density policy, write $`m_{rs},m_{rc},m_{ps},m_{pc}`$ for remove/shift, remove/clip, preserve/shift and preserve/clip, and $m_u$ for untreated. The paired mean removal effect, clipping effect and interaction are

$$
\begin{aligned}
E_{\mathrm{remove}}&=\tfrac12[(m_{rs}-m_{ps})+(m_{rc}-m_{pc})],\\
E_{\mathrm{clip}}&=\tfrac12[(m_{rc}-m_{rs})+(m_{pc}-m_{ps})],\\
E_{\mathrm{interaction}}&=(m_{rc}-m_{rs})-(m_{pc}-m_{ps}).
\end{aligned}
$$

Evaluate each adjusted-minus-untreated contrast $m_t-m_u$ individually, where $t$ ranges over the four adjusted treatments. Preserve interval arithmetic, metric direction, and the actual eligible populations. Comparing treatment effects across distinct expression representations evaluates representation-dependent effects descriptively.

## Verification

Use existing VIPER declarations and reusable certified metrics rather than ad hoc scripts. Declare shared data preparation and coefficient fit as stages with named artifacts; the four independently addressable fit stages consume the same coefficient artifact within a block. Record original cell/gene identities, coefficient/offset bytes, paired RNG digests, fit settings, candidate occurrences and both clustering results. Require existing certified scalar mean, rate, interval and contrast proofs. Add the nuisance transformation proofs specified in the contract: intercept relation, nonnegative shift and clip, shift preserves pairwise differences, and paired factorial contrast; inspect existing proof modules before introducing new declarations. Use the project parallel Lean executor. GPU pseudoinverse results require a separate numerical correspondence check with pinned tolerances, including centered/full-rank and rank-deficient test cases and held-out minima. Exact algebra proves the transformation identities given the stated premises; numerical verification and biological relevance are distinct obligations. Validate typed Python with Ruff and Pyrefly and exercise focused checks before a frozen source commit and push.

## Execution tranches and ownership

**Gate 0 — shared freeze.** Obtain CNMF-02 verified score/recovery/fidelity outputs, select at most two distinct expression representations and freeze the exact artifacts and common metric policy. Reuse the count-variance reference as required by the common protocol. Prepare one shared nuisance artifact keyed by exact cell IDs and freeze training scaling. Implement one shared typed transformation/launcher and corresponding Lean checks. Commit and push before any fit.

**Wave 1 — independent representation blocks (two GPUs).** Worker A owns representation #1, Worker B representation #2. Each independently fits a single coefficient matrix, derives the four treatments and fits 48 restarts (four banks of 12); each reuses its authenticated untreated bank. Both run the same committed implementation, fixed configuration and verifier revisions. With two selected representations this is eight new NMF banks, 96 restarts in total; the density comparison adds consensus work rather than NMF refits. Use separate run/receipt directories and disjoint result ownership. With only one shortlisted representation, split the four treatments across GPU workers after publishing the shared coefficient artifact; each worker fits both shift and clip under its assigned intercept policy. Preserve shared initialization identities and the complete paired inventory.

**Wave 2 — overlap diagnostics and fits.** As each immutable candidate bank is verified and available for authenticated recovery, score both density policies and the two references using one common implementation. Overlap CPU/Lean verification, independent grade work and GPU fitting when resource usage permits. Reuse candidate banks for CNMF-05 aggregation work if the charter is approved, without delaying CNMF-03. No GPU idle time waiting for unrelated publications; verify each consumed artifact before downstream use.

**Wave 3 — join and decide.** The integrating worker collects the five-arm by representation by density table, checks completeness, computes the signed contrasts, confirms all verified run and artifact references and appends journal results. Keep failed and undefined arms visible. Use the same Pareto criteria as CNMF-02: separation, recovery, coverage, common-target fidelity, residual nuisance association and external correspondence. Prefer a simpler nondominated treatment; choose at most two full preprocessing pipelines for CNMF-04, retaining uncertainty where endpoints conflict. CNMF-04 must await this freeze; its unregularized banks can then be reused. No confirmation data are inspected in this screen.

## Results and interpretation

**Evidence recovery, 20 December 2026.** The [representation experiment](../cnmf_representation/JOURNAL.md) supplies frozen arm 101. The [evidence index](evidence.jsonl) contains 24 completed adjusted score runs and their paired common-target fidelity results, with candidate/consensus digests, terminal and output artifact hashes, exact endpoint enclosures, original metric occurrences and measurement-file hashes. The audit authenticated the bytes of the stored artifacts and matched displayed metric references to certified records. No NMF refit was performed. These are development-population observations.

### Additional background and detection treatments

Let $Z_{ij}=10^4 C_{ij}/(L_i\sigma_j)$ be representation 101. For a frozen gene intercept $\widehat\alpha_j$, the threshold trajectory uses
$$
X_{ij}^{(\tau)}=\max(0,Z_{ij}-\tau\widehat\alpha_j).
$$
The intercept-only clip is $\tau=1$. For the paired-channel representation, let $r_{ij}=Z_{ij}-\widehat\alpha_j$, $r_+ = \max(0,r)$, and $r_-=\max(0,-r)$. The ordinary signed channels retain the two nonnegative magnitudes; the linear double arm instead encodes $(r_+,2r_-)$. Selective negative channels multiply $r_-$ by $\mathbf 1[C_{ij}>0]$ or $\mathbf 1[C_{ij}=0]$. Recover the signed gene projection using the original channel encoding; weighted and inverse-scaled projections remain distinct score populations.

The count-based background uses training-derived rate $\widehat\lambda_j$ and expected count $\mu_{ij}=L_i\widehat\lambda_j$. The Poisson residual divides $C_{ij}-\mu_{ij}$ by $\sqrt{\mu_{ij}}$; the NB10 variant divides it by $\sqrt{\mu_{ij}+\mu_{ij}^2/10}$. The binary indicator $A_{ij}=\mathbf 1[C_{ij}>0]$ can instead be centered by its training detection frequency or standardized around the modeled probability $p_{ij}$. Poisson gives $p_{ij}=1-e^{-\mu_{ij}}$; NB10 gives $p_{ij}=1-(1+\mu_{ij}/10)^{-10}$. The standardized residual is $(A_{ij}-p_{ij})/\sqrt{p_{ij}(1-p_{ij})}$, with frozen numerical guards and clipping in the implementation. The detection-MLE variant fits the Bernoulli exposure likelihood with half a detected and half an undetected pseudo-cell, then uses the same two-channel residual encoding. Learned background is a separate additive fitting treatment.

The evidence index pins the precise source revision of each run; follow `src/bami/data/cnmf_background.py` and `src/bami/data/cnmf_detection.py` at those revisions. These extensions were not part of the original four-treatment factorial; they are follow-up development comparisons.

### Primary density, covered population

For nonnegative arms the table selects `report.primary.internal.covered`; for signed-channel arms it selects `report.primary.signed_internal.covered`, as recorded by the original scoring implementation. Dixit values use `external`, mean-z difference, covered, reference-one-to-one mean. RMSE uses the original common-target verified enclosure. A common inverse-SD scoring coordinate for every representation is still a separate diagnostic; the present geometry values are not asserted to share that coordinate.

| Treatment | Programs | Consistency ↑ | Separation ↑ | Dixit-11 ↑ | Dixit-17 ↑ | Development RMSE ↓ | Training mass ratio (descriptive) | Producing run |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Untreated 101 | 23 | 0.8202 | 0.5326 | 0.2456 | 0.2379 | 0.3407 | 100% (baseline) | `01MA83W7JRP9QY9S04CN207AMQ` / fidelity `01MA8D20HMFEAJF82X4X3GCPV9` |
| Preserve intercept + shift | 22 | 0.7825 | 0.3618 | 0.2127 | 0.2036 | 0.3431 | 160.10% (replayed) | `01MA8MA4E5BDY9XHJ17CJ1B1AP` |
| Remove intercept + shift | 21 | 0.7835 | 0.3653 | 0.2055 | 0.1888 | 0.3434 | 159.99% (replayed) | `01MA8M3KE0STJV5S6BKEH3AW61` |
| Nuisance only + clip | 22 | 0.8358 | 0.5556 | 0.2350 | 0.2241 | 0.3423 | 101.62% (replayed) | `01MA8KWW8VN2J3DHX8EAGBTV75` |
| Full regression + clip | 22 | 0.8952 | 0.7146 | 0.2569 | 0.2278 | 0.3441 | 48.04% (replayed) | `01MA8KNM2M1TWTP4D0GZ9DACEG` |
| Intercept threshold 0.5 | 25 | 0.8710 | 0.6489 | 0.2527 | 0.2435 | 0.3413 | 71.44% | `01MA8PXNRMXHF3RGM92WSER975` |
| Intercept only + clip | 21 | 0.8924 | 0.7041 | 0.2612 | 0.2292 | 0.3436 | 48.35% (replayed) | `01MA8N9TPD37FKHT3B1BY8X9T5` |
| Intercept threshold 1.5 | 26 | 0.9058 | 0.7455 | 0.2538 | 0.2156 | 0.3455 | 33.41% | `01MA8Q5G4J24J0KS4FRY3RP8QZ` |
| Intercept threshold 2 | 22 | 0.9316 | 0.7932 | 0.2115 | 0.1838 | 0.3474 | 24.07% | `01MA8QCX0CEQABD4JHMZEE1WCZ` |
| Poisson clip | 27 | 0.9396 | 0.8263 | 0.2455 | 0.2204 | 0.3437 | 54.82% | `01MA8PG21AA8V6224TS3CCZWZE` |
| Learned background | 24 | 0.8155 | 0.5305 | 0.2323 | 0.2319 | 0.3406 | 100.00% | `01MA8R19893RABJHX6Z33GYSG6` |
| Signed channels | 24 | 0.7890 | 0.8185 | 0.2710 | 0.2470 | 0.3420 | 96.69% | `01MA8R8ZNTPM5BJ1PR90HY83JC` |
| Detection indicator | 7 | 0.8045 | 0.3654 | 0.1200 | 0.1071 | 0.3479 | 58.09% | `01MA8X1K79AQ44FM5QS6F5BK3C` |
| Guarded SD-scaled detection | 7 | 0.8621 | 0.0916 | 0.0826 | 0.0838 | 0.3572 | 249.81% | `01MA8X8HZ58HYTWJGSE09RM4QF` |
| Centered detection | 11 | 0.6066 | 0.6228 | 0.1772 | 0.1454 | 0.3467 | 46.51% | `01MA8XFP1JQTMM65D88SCX9MVF` |
| Poisson detection residual | 25 | 0.8514 | 0.8615 | 0.2380 | 0.2215 | 0.3455 | 105.51% | `01MA8XVFNPVHEFFSZZEG6EQZA2` |
| NB10 detection residual | 23 | 0.7758 | 0.7795 | 0.2397 | 0.2159 | 0.3449 | 105.27% | `01MA8Y7JH2TY7G4521W71ZCGHV` |
| Linear residual, detected negative | 24 | 0.8703 | 0.7237 | 0.2660 | 0.2341 | 0.3432 | 54.94% | `01MA8YZH75Q0SJF0X4H8WF2K6C` |
| Linear residual, zero negative | 26 | 0.8065 | 0.8170 | 0.2527 | 0.2522 | 0.3419 | 90.10% | `01MA8YKJ2RX16XCC0172VS8Y6N` |
| Linear double channels | 24 | 0.6849 | 0.6566 | 0.2943 | 0.2635 | 0.3411 | 145.04% | `01MA8WM4HZVYVMN5604FBFSWHW` |
| NB10, detected negative | 25 | 0.9060 | 0.8050 | 0.2530 | 0.2167 | 0.3433 | 59.11% | `01MA9077129XK9Q55JGAVADXZ4` |
| NB10, zero negative | 26 | 0.8771 | 0.8782 | 0.2754 | 0.2413 | 0.3431 | 96.20% | `01MA8ZT1D02C7NCW6HV6AAM4WN` |
| NB10 full channels | 28 | 0.8620 | 0.8870 | 0.2741 | 0.2572 | 0.3425 | 103.60% | `01MA8ZCWT502ENNBSBM60PB8KY` |
| Detection MLE | 13 | 0.6595 | 0.6991 | 0.2198 | 0.1957 | 0.3453 | 104.88% | `01MA8Z85GFACR7DA76V66FR3SS` |
| Detection MLE double | 15 | 0.7221 | 0.6443 | 0.2406 | 0.1974 | 0.3455 | 157.26% | `01MA8ZP7GWW4VMXFPFK5G4YJSJ` |

Mass ratios are the existing training diagnostics `diagnostics.train_transformed_to_101_mass_ratio` or `train_mass.mass_ratio_to_101`; these stored scalar summaries do not have separate certified metric occurrences. Different coordinate units (e.g. Pearson residuals and doubled negative channels) make the ratio a magnitude diagnostic rather than a common measure of retained positive expression. Five original OLS arms are filled from the independently checked replay below. A dash means that this specific field was absent in the recovered report. The original `detection_scaled` fit has a published terminal record, but its score run was not found; the guarded-scaled arm is distinct.

Score stage `score_shared_bank`, artifact `scores`; fidelity stage `score_adjusted_fidelity`, artifact `fidelity`. Every individual run is linked to the exact artifact and measurement file in the evidence index. The common-target MSE measures development reconstruction in a common scale, rather than reconstruction loss in each arm's native input coordinates.

### Interpretation and remaining checks

The intercept threshold trajectory orders separation monotonically upward (0.5326 at zero, 0.6489 at 0.5, 0.7041 at 1, 0.7455 at 1.5, 0.7932 at 2), while the best Dixit-17 score within this trajectory occurs at 0.5 and then declines. Development RMSE worsens as the threshold increases. Thus the geometric criterion by itself would prefer stronger clipping than the biological and fidelity criteria.

The linear double-channel arm reaches the best recovered Dixit-11 and Dixit-17 means (0.2943, 0.2635) among the recovered adjusted score runs. NB10 full channels and NB10 zero-negative channels achieve much higher signed-space separation while preserving competitive Dixit correspondence. The evidence supports keeping biologically promising alternatives rather than selecting by separation alone.

The original published Pulver run covers the eight untreated representation arms only. The signed-channel and NB10 candidates require a common-population Pulver comparison with original gene identifiers, independently specified inverse-scale projection and matched nulls before a biological ranking is treated as final. Earlier exploratory projected results are not inserted as certified results. Separate certification of the other stored mass summaries and split recovery outside arm 101 remain open. The original CNMF-01 score now has a [published replay](../cnmf_filter_scores/JOURNAL.md). No confirmation data were examined in this recovery.

### Recovery of five missing training-mass ratios — 20 December 2026

The [frozen replay script](replay_mass.py) and [Lean checker](MassReplay.lean) were first committed before execution at `cdaffc40cae68872d04234ac1a00c077cd7417d0`. The formatted and lint-clean Python source was committed at `32e99efc1642e46fb682b4ce3029f8e536cd002a` and replayed again, with identical evidence other than its source hash. Ruff and Pyrefly (basic preset) report zero errors. The original count partition and coefficient artifact were retrieved by their recorded SHA-256, with all cell and gene axes and binary64 training SD checked against each archived candidate bank. The CUDA transformation used the original binary32 operation sequence; negative counts and negative mass were checked against the original fit summaries for all five treatments. No NMF was refitted.

For each stored finite nonnegative binary32 coordinate, let $m$ be its integer significand and $e$ its biased exponent. Its value is $m2^{\max(0,e-1)}2^{-149}$, including subnormals. Let $b_e=\sum m$ over all coordinates in exponent bin $e$. The exact mass ratio is

$$
\frac{\sum_{e=0}^{254} b^{(X)}_e2^{\max(0,e-1)}}{\sum_{e=0}^{254} b^{(Z)}_e2^{\max(0,e-1)}}.
$$

CUDA int64 scatter-add and an independent NumPy binary64 integer-bin reduction agreed exactly; the integer bound is below $2^{53}$ per bin. Lean independently evaluated the exact bin sums and ratio, using the existing rational division specification. The [mass replay record](mass_replay.json) preserves all 256 bins, exact fractions, and data/source/checker hashes. This constitutes an independent exact arithmetic replay of the reconstructed matrices, not a new VIPER MetricResult occurrence. Different hardware's floating-point matrix products are not guaranteed to reproduce the original bit pattern; the original observed negative counts and masses and SD agreed on this replay.

| Treatment | Relative mass | Negative entries before projection |
|---|---:|---:|
| Intercept only + clip | 48.346429% | 11,264,739 / 16,730,000 |
| Nuisance only + clip | 101.615153% | 4,308,152 / 16,730,000 |
| Preserve intercept + shift | 160.099284% | 4,308,152 / 16,730,000 |
| Full regression + clip | 48.039307% | 11,251,100 / 16,730,000 |
| Remove intercept + shift | 159.988632% | 11,251,100 / 16,730,000 |

Minimum shifting adds roughly 60% coordinate mass; removing the intercept and clipping retains roughly 48%. The latter greatly increases geometric separation at the expense of mass and a small deterioration in common-target fidelity. The mass statistic alone does not validate biological realism.
