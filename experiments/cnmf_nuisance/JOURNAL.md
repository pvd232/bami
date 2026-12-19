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

Pending. Append verified per-arm results, elapsed fit and scoring times, exact artifact and metric references, comparison denominators and limitations. The separate historical pilot justifies the hypothesis; it cannot fill the new treatment cells.
