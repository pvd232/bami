# BAMI cNMF ablation campaign

**19 December 2026 — Proposed research protocol, awaiting scientific review.** No new experimental results are asserted here. [Contract](../../contracts/cnmf-ablation.md) · [Execution checklist](../../checklists/cnmf-ablation.md) · [Current manuscript](../../paper/latex/main.tex).

[Execution tranches and per-experiment journals](EXECUTION_PLAN.md).

## Scientific question

Which choices make control-cell transcriptional programs individually recoverable across independent fits, while preserving biological information useful to the associative-memory model? A program bank must supply distinguishable, useful memories rather than merely a high within-fit score.

Reference: Kotliar et al. (2019), [eLife 8:e43803](https://doi.org/10.7554/eLife.43803), Methods pp. 15–17. Their UMI-count analysis uses variance-scaled selected counts without library-size or log transformation; density filtering precedes Euclidean K-means, and coordinate medians are L1-normalized. BAMI uses Seurat v3 with biological exclusions, library normalization/log1p, nuisance subtraction, nonnegativity correction, L1 program regularization, distinct-restart coverage and arithmetic centroids. Keep the gene panel fixed for this campaign so we isolate the high-priority differences. V-score versus Seurat and broad rank searches are deferred.

## Existing evidence (exploratory historical records)

- [Historical control fit](../bami_preparation/runs/baseline/01M9T4BSFRVMK5YZMV0935DDT6/resolved.yaml): 12 × 30 candidates, 2,000 genes.
- [True cosine panel](../control_similarity/runs/true_cosine/01MA5BMMX54TYC7QWYDHX6JW5S/resolved.yaml) uses a restricted 51-pair population; the factorial comparison uses all eligible pairs.
- [Split-half recovery journal](../consensus_recovery/JOURNAL.md): 462 complementary partitions; mean matched cosine 0.900862, recovery including unmatched centers 0.804591; original identities 7/21 and 13/15 often share a nearest center. Program numbers are local to the original fit; no biological equivalence or merge is established.
- [Intercept × nonnegativity run](../control_preprocessing_factorial/runs/paired/01MA6FWJRNNB73PBVV64BGYM6B/resolved.yaml), [native measurement records](../control_preprocessing_factorial/runs/paired/01MA6FWJRNNB73PBVV64BGYM6B/attempts/1/measurements/compare_factorial_preprocessing.preprocessing_cosine_summary.jsonl) (decoded binary64 values, rounded here to six decimals, positions 0–3 in declared condition order):

| Intercept | Nonnegativity | Mean separation | Mean consistency | Eligible comparisons |
|---|---|---:|---:|---:|
| Remove | Shift | 0.252889 | 0.744515 | 7,456 |
| Preserve | Shift | 0.240156 | 0.745161 | 6,103 |
| Remove | Clip | 0.630547 | 0.807090 | 15,733 |
| Preserve | Clip | 0.312574 | 0.747904 | 9,743 |

Clipping after removing the intercept is a strong exploratory candidate. The populations differ between arms; the summary was recorded as native and requires current replay before being used as certified paper evidence. The earlier run leaves regression versus untreated expression unresolved.

## Common protocol and endpoints

Let n denote the number of training controls, p=2,000 the common gene panel, R=12 the restart count, K=30 the number of factors per restart. Source cell IDs, ordered gene IDs and seed/initial RNG identities are explicit. Freeze a training/development/confirmation control split before new comparisons (use independent batches when possible, otherwise stratified disjoint cells and describe limitation). Fit gene selection, normalization statistics, nuisance coefficients, density thresholds and any decoder on training controls only. The historical full-control runs are explorations; they cannot be used as a disjoint confirmation split retroactively.

Each candidate retains its original identity (restart r, component k) and binary32 coordinates. Use the same paired restart bank across arms with identical dimension and seed where applicable. Fix iteration budgets, bounds, K-means seed/initializations, and record convergence and saturation. Preserve all arms, including undefined/failed arms. No outcome-dependent removal of runs.

Primary descriptive endpoint: mean true cosine separation. For cluster a and restart r, G_ar is the set of candidates assigned to a in r. For nonempty G_ar,G_bs, S_ab^rs is the arithmetic mean of true cosine over all Cartesian pairs between those groups. For each eligible tuple (a,b,r,s), a<b and r<s, both clusters must occur in both restarts:

    Delta_abrs = (S_aa^rs + S_bb^rs - S_ab^rs - S_ba^rs)/2.

Average Delta over the complete eligible tuple inventory. Also report mean consistency (equal restart-pair weight within each cluster, equal cluster weight across retained clusters), sign counts, and separate within-arm and retained populations. Report actual candidate/cluster counts and coverage both across all K clusters and conditional on retention. Record empty populations as undefined.

Independent recovery: for split-half retained-center sets A,B, maximize the sum of true cosine over one-to-one matches M; divide by max(|A|,|B|), so unmatched centers receive zero credit. Also report matched-only cosine, unmatched counts, nearest-neighbor margins, shared-center identity failures. A split reuses restarts; the 462 descriptive splits share sampling units. Use the same predeclared 32 complementary splits for development screening (fixed seed and inventory), then all 462 for finalists. Improvement requires evidence beyond a higher score after discarding programs.

Fidelity: report each arm's own input-space reconstruction error descriptively. Compare representations on the same held-out normalized-log expression target using a common prespecified decoder family trained on training-control usage vectors only (e.g. a linear ridge readout with one fixed tuning protocol); score reconstruction after inferring held-out usage with fixed programs. This measures representational fidelity; perturbation forecasting is a separate task. Report input dimensionality/density, clipping mass, variance, residual nuisance association, per-program usage, and biological marker/enrichment diagnostics. Compare RMSE only on a common target scale. Downstream perturbation prediction will use disjoint perturbation splits without access to observed targets.

Selection: keep a Pareto shortlist on separation, independent recovery, retained count/coverage, common-target fidelity and nuisance association. Prefer a dominating simpler arm; otherwise retain at most two scientifically distinct finalists and record the tradeoff. Freeze the precise confirmation criteria and any noninferiority margins before opening held-out results. No automatic selection by a single within-fit score.

## CNMF-00 — Freeze evidence and inputs

Reconcile current VIPER data lineage, rebuild or hydrate the raw atlas/control-panel artifacts and certify metrics before using them to make publication claims. Record exact source revisions, artifact/field selectors, input split and planned metric definitions. Verify the historical reference results separately; the new full-pair estimand and old 51-pair estimand must remain distinct. Require appropriately verified summaries before using new campaign results as verified metrics.

## CNMF-01 — Density filtering × restart coverage

Question: are unstable consensus identities caused by isolated candidates, inadequate support across restarts, or both?

Let g_i be candidate i's stored normalized gene-weight vector and N_L(i) its L nearest other candidate occurrences, excluding itself and resolving exact ties by stable occurrence identity. Proposed L=max(1,floor(0.3 R)), explicitly a rounding convention for this experiment. Define

    d_i = (1/L) sum_{j in N_L(i)} ||g_i - g_j||_2.
    keep_density(i) iff d_i < tau.
    coverage(a) = |{r : G_ar is nonempty}| / R.
    keep_coverage(a) iff 10 * |{r : G_ar nonempty}| >= 7 * R.

Calibrate tau on development data by inspecting the distance distribution; freeze the absolute threshold and nearby sensitivity values before evaluation. The dataset-specific neighborhood can contain several candidates from a single restart. On already L2-normalized binary32 coordinates compute true Euclidean distance directly; their stored norms can differ from one by rounding. Fit K-means after optional candidate filtering and before optional coverage filtering. If fewer than K valid candidates remain or clustering is undefined, fail visibly rather than substitute a smaller K.

| Arm | Density prefilter | Coverage postfilter |
|---|---|---|
| F00 | Off | Off |
| F10 | On | Off |
| F01 (BAMI) | Off | On |
| F11 | On | On |

Reuse archived banks; no NMF refit. Measure prefilter survivor fraction, retained count/coverage, full eligible separation, split-half recovery/fidelity, missing identities. A filter may discard a rare but real program: support and fidelity are required counterweights. For the first exploratory factorial, the user selected run 01MA6FWJRNNB73PBVV64BGYM6B, stage fit_remove_intercept_clip, artifact candidates, as the single fixed bank. Other historical arms remain context. Select a provisional filtering rule rather than claim it generalizes to every expression transformation. See the [dedicated CNMF-01 journal](../cnmf_density_coverage/JOURNAL.md). Carry the unfiltered and BAMI references forward on new banks.

## CNMF-02 — Library size × log1p × variance scaling

Question: which representation of expression best preserves additive, distinguishable programs?

Let C_ij be the raw count for cell i and selected gene j; let L_i be the full-atlas count sum before panel restriction. Let l,g,s in {0,1} indicate library normalization, logarithm and gene-wise variance scaling. Define

    B_ij(l) = C_ij                  if l=0
              10000 C_ij / L_i      if l=1.
    Y_ij(l,g) = B_ij(l)             if g=0
                log(1+B_ij(l))      if g=1.
    sigma_j(l,g) = SD_train_i(Y_ij(l,g)).
    X_ij(l,g,s) = Y_ij(l,g)         if s=0
                  Y_ij(l,g)/sigma_j if s=1.

Declare the SD convention; a zero/invalid standard deviation is an explicit common-panel eligibility failure or a predeclared training-only common mask, never an arm-specific silent column deletion. No mean centering. Standard deviations and panel remain fixed on confirmation controls. Factorization on Y/sigma weights squared error in Y-space by 1/sigma_j^2. Log transformation changes both the scale and additive model.

Run all eight (l,g,s) configurations with nuisance regression off and program/cell penalty zero to isolate representation effects. (0,0,1) is the count-scaling reference with BAMI's fixed gene panel and solver; a full reproduction would also change those choices. (1,1,0) is normalized-log with no regression. For d binary factors and scalar arm summary m_x, x in {0,1}^d, define the contrast for each nonempty subset U of factor indices:

    E_U = [sum_{x in {0,1}^d} (-1)^(|U|-sum_{u in U} x_u) m_x] / 2^(d-|U|).

For a single factor this is the average treatment-minus-baseline difference; for two factors it is the mean difference-in-differences over the remaining factors. The three-factor effect is the difference of the two-factor effects. Use interval arithmetic through the contrast. Each arm has its own eligible comparison population, so effects compare arm-specific estimands. Reuse new banks for CNMF-03/04 wherever identities match. Eight new banks (96 NMF restarts per screen seed). Inspect convergence and factor-bound saturation across scales.

## CNMF-03 — Nuisance regression and nonnegative transformation

Question: does regression remove technical interference or biologically useful variation, and does the clipping result depend on the expression representation?

For the leading one or two input representations Z from CNMF-02, let Q contain training-standardized mitochondrial fraction and IEG measurements (same rows as Z); D=[1,Q]. Fit coefficients B using the actual Gram-matrix pseudoinverse. With B_0 the intercept row and B_Q the nuisance rows, define

    untreated:      X = Z
    remove:         A = Z - 1 B_0 - Q B_Q
    preserve:       A = Z - Q B_Q
    shift:          X_ij = A_ij + max(0,-min_train_i A_ij)
    clip:           X_ij = max(0,A_ij).

Cross remove/preserve with shift/clip and include untreated, keeping all else fixed (penalty zero). Historical four-arm evidence is a pilot; run the new selected representation separately. Reuse untreated banks from CNMF-02. Four new banks per chosen representation. Always run the four conditions on the leading representation; repeat on a second if selected as a finalist. Quantify negative fraction, magnitude, clipping mass and post-adjustment means, plus nuisance association and biological/fidelity endpoints. Apply training coefficients/offsets on held-out controls. Shift can leave genuinely negative out-of-support held-out values; use a declared final zero projection for the held-out usage refit and record its affected count/mass separately, rather than re-estimate minima on held-out cells.

## CNMF-04 — Program regularization

Question: is reproducibility driven by the representation or the regularizer and numerical factor bounds?

For X approx W H, the BAMI joint-update rule with l1_ratio=1 nominally addresses

    J_lambda(W,H) = 0.5 ||X - WH||_F^2 + lambda ||H||_1
    W,H >= 0; lambda_W = 0.

Current lambda=10; compare lambda in {0,1,10} on each of at most two leading full preprocessing pipelines. The unregularized bank is already available. Two additional banks per finalist. With positive t, (tW,H/t) gives the same reconstruction and decreases the H penalty when t>1; lower/upper bounds and a finite iteration budget therefore matter. Record objective components, factor norms, bound saturation, convergence, separation, recovery and common-target fidelity. Absolute penalties depend on input scale; cross the penalty levels on both finalists rather than assume a globally transferable coefficient. No claim of global NMF optimality.

## CNMF-05 — Consensus aggregation (cheap follow-up; proposed)

Question: does averaging candidates overweight restarts that contribute multiple factors to a cluster? With A_a the candidate occurrences assigned to a, R_a={r:G_ar nonempty}, and j a gene coordinate:

    mean_a,j = sum_{i in A_a} g_ij / |A_a|
    median_a,j = median_{i in A_a} g_ij
    balanced_a,j = sum_{r in R_a} (sum_{i in G_ar} g_ij / |G_ar|) / |R_a|.

Fix membership and compare the three aggregation rules. For even population size define median as the mean of the middle two sorted values. Zero-norm centers fail explicitly. Apply the same declared L1 convention for usage comparisons. Candidate-based Delta cannot distinguish aggregators with unchanged assignments; use center recovery, reference identity collisions, common-target fidelity and usage stability. No new joint NMF fits; refit W only where required. If results are indistinguishable, prefer the simpler existing mean. This is worth doing despite medium priority because its cost is small.

## CNMF-06 — Confirm and freeze the memory representation

Use untouched confirmation controls and independently seeded candidate fits for the selected BAMI pipeline(s) and count-variance reference. Predeclare the number of independent seeds (proposed at least 3) and sampling units according to available batches. Treat the 462 overlapping split statistics as descriptive; reserve independent replication for disjoint sampling units and repeated seeds. Report paired effect sizes and uncertainty at actual independent sampling units; include all comparative arms in the record. If conclusions depend on the fixed K=30 assumption, perform a focused K={20,30,40} sensitivity using the chosen pipelines before freezing. No broad rank sweep by default. Retain provenance for final bank, gene axis, scale, coverage, usage readout and limitations. Freeze only after the acceptance rules in the contract hold; if there is a material tradeoff, user approves the choice before the held-out evaluation or records an exploratory redesign.

## CNMF-07 — Handoff to the Hopfield paper

Use frozen control programs as a candidate memory representation; biological attractor claims require separate evidence. Next paper sections are proposed: (1) associative-memory formulation (state space, memory encoding, query, energy/update and readout), (2) controlled retrieval and stability tests, (3) perturbation inference against same-data simple and strong baselines with held-out perturbations, (4) memory-bank and association-mechanism ablation, calibration/error and biological interpretation, (5) limitations and exact reproducibility. Confirm the actual Hopfield model and target before specifying those experiments; the current manuscript contains no finalized Hopfield equations.

## Compute and ordering

CNMF-00 before claims; CNMF-01 reuses prior candidates; CNMF-02 isolates the input representation; CNMF-03 uses its finalists; CNMF-04 holds preprocessing fixed; CNMF-05 reuses fitted banks and assignments; CNMF-06 confirms without development-set leakage; CNMF-07 consumes the frozen bank. Screen estimate: 8 + 4–8 + 2–4 = 14–20 new 12-restart banks (168–240 restarts) per development seed, plus independent confirmation and any targeted rank checks. No full Cartesian product of all factors. Run CNMF-01 in parallel with input preparation where independent, but freeze provisional downstream comparison policy before interpreting new arms. Save each bank once and reuse it for consensus/diagnostics.

## Observation template (append only after execution)

ID · hypothesis and contrast · input/axis/split reference · source revision · VIPER run/stage/metric reference and selector · Lean theorem/checker/replay identity · exact result/enclosure/rounding · denominator and population · status/uncertainty · interpretation · dependency decision. Preserve negative and null results. No placeholder numeric evidence.
