# cNMF experiment and evidence contract

Revision 1 · 2026-12-19 · Proposed, awaiting reviewer approval · execution_mode = "relaxed"

[Scientific journal](../experiments/cnmf_ablation/JOURNAL.md) · [Checklist](../checklists/cnmf-ablation.md). This is a new campaign, separate from the existing [VIPER measurement policy](viper-measurements.md); it neither amends that policy nor closes its outstanding requirements. Initial source inspected: BAMI a81fb0736f1df42345d0883405c6548c75fe7017, VIPER 1cbd6722ed624d03e29072fb99d74715b3046ad2. Draft based on BAMI 1a698e24e0875e65320eca3a553d8d6c12ca50de (checkpoint plus updated VIPER pin 25c1a37aee7b6276b319f666ea7e45c520a331d0); revalidate the numerical verification path at execution.

## Guarantee and scope

Every scientific comparison changes only its declared factors, uses the prescribed input and population identities, exposes the contrast and its limitations, and links retained evidence to the exact declared computation. Each requirement receives a Lean theorem for the formal claim and a production correspondence check; empirical biological conclusions require observed data. Require the full approved claim for closure. No experimental execution, NMF changes, or publication claims are authorized by this draft. Prior native observations remain native until independently replayed and bound to the appropriate claim. User approves substantive protocol and selection decisions.

Domains: training controls, one declared gene panel, 12 restarts and 30 factors per restart during screening. Nonnegative finite expressions, valid positive library sizes and norms, explicit ordering and membership, training-only fitted transformation quantities, identical declared seeds and comparison policies. Independent confirmation data remain separate. Empty or ambiguous populations fail/are explicitly undefined; no silent fallback that issues a verified value. No claim of globally optimal NMF, biological causality, or proof of empirical improvement.

### CNMF-00 — Freeze evidence and inputs

Owner — BAMI pipeline, VIPER plan/stage bindings, diagnostics/replay; existing Bami.Certification.Selection, Reference and current metric definitions. Dependencies — none.

Acceptance — A new run binds raw counts, transformations, exact ordered cells/genes, nuisance and split artifacts to one resolved provenance DAG; training/confirmation are disjoint and all learned statistics use training only. Evidence identifies candidate bank and comparison inventory; historical 51-pair and full-pair claims cannot substitute for each other. A paper result requires authenticated publication/replay with exact selector and denominator.

Checks — Replay existing evidence separately; submit reordered cells/genes, missing or overlapping split IDs, altered source words, substituted run/field, undeclared selection and mismatched policy. Reject all; record revision, environment and input/artifact digests.

Lean — Proposed Bami.Certification.CnmfProtocol.input_and_split_contract: faithful ordered decoding, disjoint membership, declared fit/application provenance, complete claim binding; reuse Selection.ordered/select_spec/enumerate_spec/unique_keys and Reference. Callback/host authentication, actual artifact acquisition and data ownership remain independently checked premises, never theorem conclusions deduced from supplied digest alone.

### CNMF-01 — Density filtering × restart coverage

Owner — new diagnostics/consensus filtering and existing control_programs clustering. Dependencies — CNMF-00.

Acceptance — Same authenticated candidate occurrences across four factorial arms; density decision uses the declared L nearest different occurrences with deterministic ties, mean Euclidean distance and fixed tau; after optional clustering prefilter, coverage counts each restart once, retains iff exact 10c>=7R. Preserve inventories, all assigned labels and valid denominator; compute full declared outcomes. Invalid norms/coordinates, undefined density, insufficient candidates, ambiguous decisions, duplicate identity or empty required populations are rejected or marked undefined.

Checks — Exact small fixtures: duplicate restart membership, threshold equality, tie by stable ID, zero norm, invalid row, missing/duplicate candidates, altered tau and changed bank. Recompute held choices and compare Python to Lean. On the real bank retain candidates/labels and before/after counts, all score enclosures, split evidence and analysis receipts.

Lean — Proposed Bami.Metrics.CandidateDensity.neighbors_complete, distance_square_bounds, density_decision_sound, coverage_unique_and_threshold and Bami.Metrics.RestartSimilarity.analyzeAll plus inventory_complete. Prove ordered neighbor selection and distance/sum enclosures, classification and complete eligible domain from original binary32 words; exact squared distances determine neighbor order; rational bounds on sqrt enclose the mean distances; refine or reject ambiguity. Verify supplied K-means labels as actual authenticated outputs and membership; limit the claim to the authenticated clustering and verified membership. Existing Cosine and Selection proofs supply interval/identity machinery. Reuse certified coverage/rate ratios.

### CNMF-02 — Library size × log1p × variance scaling

Owner — BAMI data/normalize and new transform application stage. Dependencies — CNMF-00; apply the provisional CNMF-01 comparison policy before interpretation.

Acceptance — Exactly eight declared (l,g,s) combinations, no nuisance regression or penalties; shared panel, valid full-axis library sizes, declared training SD and recorded zero-variance policy. Train-fit statistics reused for confirmation. No mean centering or silent gene-axis variation. All matrices, fit configs, outcomes, main effects and interactions are attributable to the corresponding arms.

Checks — Reconstruct each transformation on small fixtures and real sampled/full inputs under a declared quantitative correspondence protocol; verify library size, nonnegativity, unchanged axes, training-only SD, all eight arm identities and deterministic factorial contrasts. Reject zero library size, invalid SD, double log, mismatched axes or undeclared arm. Compare target-space reconstruction only in common coordinates.

Lean — Proposed Bami.Metrics.InputTransforms.library_scale_nonnegative, variance_scale_nonnegative, weighted_reconstruction_identity and factorial_domain_complete. Existing Normalize.scalingError covers arithmetic residuals for pre-log scaling; prove exact rational scaling/nonnegative domains and weighted loss relation, including positive sigma premises. Log1p and floating-point SD require declared interval/reference evaluation or checked numerical correspondence; no exact-rational claim for transcendental results. Bami.Metrics.CosineEndpoints (proposed) certifies scalar mean/contrast endpoint operations and interval containment; independent structured replay checks the input summaries.

### CNMF-03 — Nuisance regression and nonnegative transformation

Owner — control_programs.py, control_preprocessing_factorial.py and new untreated arm. Dependencies — CNMF-02.

Acceptance — Untreated plus complete remove/preserve × shift/clip design for each selected representation; same fitted coefficient matrix across adjusted arms and no selection using held-out cells. Transformation matches the journal definitions, training offset and confirmation projection policy. Report pre/post negative counts and masses, nuisance association, recovery, fidelity and contrasts. No claim that regression alone is biologically beneficial.

Checks — Include centered nuisance columns, nonzero intercept, negative and already-nonnegative entries, equality at zero, rank-deficient nuisance design with declared pseudoinverse tolerance, divergent held-out minima, changed coefficient or treatment labels. Confirm same fit and RNG bytes and validate normal-equation/pseudoinverse residuals with pinned numerical tolerance; report all arms and projection cases.

Lean — Proposed Bami.Metrics.NuisanceTransform.intercept_relation, nonnegative_shift, nonnegative_clip, shift_preserves_pairwise_differences, paired_factorial_contrast. Show exact algebra: preserve = remove + intercept; shift with approved minimum gives nonnegative training coordinates and preserves differences within a gene; max(0,a) gives a nonnegative projection and clipping mass formula. Exact OLS centered-intercept relation conditional on centered full-rank design and exact optimum; GPU pseudoinverse correspondence requires tests with explicit numerical errors. Independent replay/rational metric specs verify claims from actual data.

### CNMF-04 — Program regularization

Owner — control_programs.py joint update and experiment config. Dependencies — CNMF-02, CNMF-03.

Acceptance — Compare lambda_H={0,1,10}, lambda_W=0, l1_ratio=1; all other fit parameters and inputs match within each block. Retain objective components, iteration/convergence checks and factor-bound saturation; scores and effects use declared populations. Interpret the penalty at its declared scale and report solver behavior empirically.

Checks — Verify configured update numerator/denominator, penalties, factor bounds and actual reconstruction/objective measurements; test a positive rescaling that preserves WH but changes H penalty, zero penalty and bound saturation. Reject altered penalty/config association or invalid objective input.

Lean — Proposed Bami.Metrics.NMFObjective.scale_preserves_product, l1_rescaling, objective_components_sound. Prove identity for t>0 and corresponding change in penalty; exact finite decoded rational arithmetic for measured objective terms with numerical bounds where needed. Relate actual GPU arrays/config to checked objective; solver execution and convergence are empirical.

### CNMF-05 — Consensus aggregation

Owner — control_programs.cluster_normalized_programs and consensus_recovery. Dependencies — CNMF-01 and available finalist banks.

Acceptance — With fixed memberships, independently compute coordinate mean, median with declared even-case convention, and equal-restart mean. Same candidate vectors and local cluster IDs; reject empty group or nonpositive center norm. Apply same L1 scaling for usage comparisons. Use consensus-vector endpoints rather than falsely attribute changes to candidate separation.

Checks — Toy cluster where one restart supplies multiple rows, even and odd sizes, outlier, empty group, zero-norm aggregate and one row/restart equivalence case. Replay aggregation and matching on target banks, compare exact bounds. Refit fixed-basis usage only as required.

Lean — Proposed Bami.Metrics.ConsensusAggregation.mean_spec, median_order_statistic, restart_balanced_mean_spec, equal_membership_invariance, l1_rescale_preserves_product. Show candidate and restart denominators and exact coordinate aggregation, nonnegative center and L1 domain; verify actual occurrence membership. Candidate separation unaffected when vectors and labels unchanged.

### CNMF-06 — Confirm and freeze the memory representation

Owner — BAMI recovery, reconstruction and paper evidence. Dependencies — CNMF-01 through CNMF-04 and CNMF-05 if adopted.

Acceptance — Apply frozen shortlisted protocols, comparators, seeds, split populations and any prespecified fidelity noninferiority rules on disjoint confirmation controls, with uncertainty estimates at independent units and actual counts. Evaluate candidate and split-half statistics without suppressing unmatched/undefined cases. Preserve all outcomes and record the user's bank selection where tradeoffs remain. A final bank identifies exact input and fitted stats, gene axis, programs, scale, usage, selection rule and evidence; no historical or confirmation tuning contamination.

Checks — Full split inventory with no missing/repeated complementary pair, independently check one-to-one assignments and objective/denominator, held-out decoder training membership, true covariance/association and common-target fidelity metrics. Reject duplicate or mismatched split units, reselected confirmation thresholds, swapped fields, rounded-away ambiguity and omitted failures. Cross-run input and field lineage check. Reuse existing recovery computation and audited pairing.

Lean — Existing Cosine square_certificate, add_contains/subtract_contains/mean_contains, RestartSimilarity.gap_contains, Selection.enumerate_spec, RestartCoverage and existing recovery proof modules; proposed CnmfProtocol.split_inventory_complete, recovery_coverage_correct, common_target_metric_spec, selection_evidence_sound. Confirm actual theorem names in recovery modules before binding and close only verified claims. Exact endpoint means, rates, factorial contrasts, MSE and other supported scalar expressions use pinned RationalSpec. Raw cosine, density and structured replay require authenticated candidate arrays and independently checked numerical evidence. Independent sampling and biological relevance remain empirical premises; the theorem establishes the calculation and decision rule given valid observations.

### CNMF-07 — Handoff to the Hopfield paper

Owner — BAMI paper and future model stages. Dependencies — CNMF-06.

Acceptance — Frozen control-state artifact is the declared memory input; explicit model query/state/target, energy or update, memory/readout and independent perturbation split must be approved before model experiments. No target leakage or substitute fitted bank. Paper claims link corresponding verified outputs and accurate method, with limitations. The Hopfield architecture remains an open design decision.

Checks — Verify program and gene-axis identities, upstream run and exact selection, model input roles, no test target in fitting/query pipeline, and paper-to-result references; reject swapped banks/genes/targets, unseen test leakage, unsupported display claims and stale references. Review actual model equations before specifying proofs and ablations.

Lean — Proposed Bami.Certification.MemoryHandoff.frozen_bank_binding and target_split_disjoint: accepted binding entails the approved ordered bank and disjoint role assignments. Model-specific invariants will require an approved architecture, including its actual state/update domain. Empirical predictive utility requires measured held-out outcomes.

## Shared certification rules

For every published metric, specify its domain, units, variable membership, weighting, undefined cases, and exact input identities; preserve exact rationals or inclusive bounded results until final rounding. Build reusable Lean definitions once; reuse proofs of interval sums, differences, signs, rounding cells, exact ratios, unique/complete selections and existing matching verification. A kernel-checked scalar RationalSpec certifies its formula on the supplied endpoints/counts; their origin requires a separate input-bound check. Independently replay the full input-bound population and arithmetic; attach its evidence and exact output comparison to the VIPER record. Use require_certified=True for supported scientific metric declarations. If structured direct registration cannot express the claim, record the standalone Lean replay and its authenticated link as a separate gate; never mark a native result certified without a valid supported proof/receipt. Existing VM-05/06 publication-policy obligations remain visible; reject unresolved correspondence or missing lineage.

Each requirement closure records exact Lean theorem names, module and pinned source/toolchain, full proposition, trusted premises, transitive axiom audit (no sorryAx or unapproved axioms), production path and checked inputs, positive/negative cases, replay command, result and durable VIPER evidence. Prove the entire formal obligation rather than only a convenient component; where external/empirical premises apply, validate those independently. Implementation remains open pending approval. Use focused checks and shared proof/compiler infrastructure across experiments.
