# CNMF-BIO — Independent validation of control-program quality

**Status:** experiment queue specified; execution pending authenticated VM access. No new producing run or scientific result is asserted by this plan. Keep this branch isolated from ongoing CNMF work.

## Question

Which candidate-bank metrics predict independently measured biological validity and useful generalization? Does stronger intercept subtraction improve reproducibility while eliminating real shared transcriptional activity, or does it reveal more biologically faithful programs? Evaluate the full available arm inventory before selecting a finalist.

### Competing hypotheses

- H1: high internal cosine consistency and separation predict biological correspondence, reproducible program recovery, and out-of-study gene prediction.
- H2: clipping improves internal geometry partly through sparsification; independent biological performance peaks at an intermediate threshold.
- H3: Dixit state matching underestimates composable programs because its references are discrete partitions. Experimentally measured phase labels and cross-study expression prediction provide complementary criteria.

No weighted total or threshold winner is defined from the previously inspected Dixit outcomes.

## Frozen inputs and provenance

- Representation 101 training/development preparation: run `01MA7P03RK5FPE1M9Z4K2KJFGT`, stage `prepare_cnmf_expression`. Preserve the existing split, panel and scaling. Keep confirmation data sealed.
- Untreated representation 101 candidates: `01MA7S7X3TNGKFYCSGD18ZR8EJ`, stage `fit_representation`, artifact `candidates`; existing grades `01MA83W7JRP9QY9S04CN207AMQ` and `01MA8D20HMFEAJF82X4X3GCPV9`. Resolve actual artifact stages and digests from authenticated manifests.
- Threshold banks: use the existing completed fit/score receipts below. Fit stages emit candidates; score stage `fit_shared_consensus` emits `consensus`. Check original score and fit manifests, exact digests and ordered gene IDs before execution. Reuse fits. The implementation of the three new threshold arms was frozen at [8a4b042](https://github.com/pvd232/bami/commit/8a4b04226e5ea505a0c52857074d3c909a6e1b42).

| Threshold | Candidate run | Score run |
|---|---|---|
| 0.5 | 01MA8PVJ0PBC6PZ4BM5W2DE4YP | 01MA8PXNRMXHF3RGM92WSER975 |
| 1 | 01MA8N942PQ5EFCFHRG8C4TFGT | 01MA8N9TPD37FKHT3B1BY8X9T5 |
| 1.5 | 01MA8PW8KH2Y3V95RTHG4DMRNE | 01MA8Q5G4J24J0KS4FRY3RP8QZ |
| 2 | inspect verified Worker A fit receipt | 01MA8QCX0CEQABD4JHMZEE1WCZ |

- Include the remaining available CNMF-02 representation banks and CNMF-03 nuisance/clip/shift/background arms once their verified receipts are available. Deduplicate identical candidate digest + policy + coverage; preserve one row per unique scientific configuration. The Worker B receipt inventory is on `research/cnmf03b-background-journals`, `experiments/cnmf_nuisance/worker_b_receipts.json` and `worker_b_intercept_clip_receipt.json`. Combine complete inventories without refitting.
- Pulver et al. (2025), DOI [10.1016/j.xgen.2025.100923](https://doi.org/10.1016/j.xgen.2025.100923): publisher chronogram download run `01MA6ZK7V5QJPV6AQG3YG7HPPH`, stage `download_k562_reference_programs`, artifact `pulver_chronogram`; reference build `01MA72YCZN6V2CNRS3D94BF8WD`, stage `build_k562_reference_tables`, artifact `pulver_rhythmicity`. Existing [reference analysis](../k562_reference_programs/JOURNAL.md) and `src/bami/data/k562_phase_enrichment.py`.
- Dixit et al. (2016), GEO [GSE90063](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE90063): counts download `01MA7ABV14AD01BTJ1HYCMBZ3Z`, artifact `wild_type_counts`; 11-state and 17-state reconstructions `01MA7AFZMWRN2XCRRJFTGAY93B`, `01MA7AD38XZQHRKPRT6W1XTSP1`, stage `reconstruct_dixit_gene_states`, artifact `state_signatures`. These are two resolutions of one external population already used in exploratory selection.
- New external corpus candidates: Srivatsan et al., [Massively multiplex chemical transcriptomics at single-cell resolution](https://pmc.ncbi.nlm.nih.gov/articles/PMC7289078/) (sci-Plex K562 vehicle controls); Norman et al., [GSE133344](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE133344) (K562 CRISPRa experimental controls, pending verified metadata). Confirm explicit treatment/control labels, sample identities, sequencing units, duplicates, assay and overlap with discovery data before admission. Pin original files, versions, hashes, and any archive extraction; analyze eligible control cells alone. Select datasets by these criteria before viewing their scores. If Norman control metadata or sample independence is inadequate, document the exclusion.

## Wave 1 — Reuse all verified program banks (CPU-friendly, parallel independent diagnostics)

### BIO-01: Pulver phase recovery

For each bank, evaluate primary density and unfiltered policies; report all clusters and the frozen distinct-restart coverage population separately. Convert the consensus artifact's policy-specific centers, ordered gene IDs, and original cluster IDs to the existing phase-enrichment schema. Assert unique canonical Ensembl IDs and exact coordinate alignment. Hold the common gene background across comparable banks fixed by the intersection of all admitted panel genes and reference genes. Freeze the eight published phase assignments and adjusted p-value < 0.05 rhythmicity threshold.

For bank $b$, program $a$, and phase $t$, let $A_t$ be the rhythmic genes assigned to phase $t$, $C_t$ their complement in the fixed common panel, and $h_{bag}$ the original program weight for gene $g$. Define the tie-aware rank effect
$$
E_{bat}=2\frac{\sum_{g\in A_t}\sum_{j\in C_t}\left(\mathbf{1}[h_{bag}>h_{baj}]+\tfrac12\mathbf{1}[h_{bag}=h_{baj}]\right)}{|A_t||C_t|}-1.
$$

Report the complete phase-by-program matrix, positive per-phase best effect, one-to-one phase coverage (unmatched phases receive zero credit), fraction of eight phases recovered and fraction of programs with phase evidence. Compare both all-program and covered-bank populations. Include per-bank BH adjustment for the complete within-bank test family and joint across-arm correction as sensitivity. Treat significance as exploratory because genes co-express; use matched permutation nulls below for effect calibration. Report rank effect rather than significant-pair count alone. Preserve broader programs that lack a cell-cycle label. Examine adjacent-phase overlap descriptively.

### BIO-02: Geometry-preserving and size/sparsity-matched negative controls

This experiment isolates what the internal metrics can establish. For a gene permutation matrix $P\in\{0,1\}^{p\times p}$ and candidate matrix $H\in\mathbb R^{m\times p}$, define $H'=HP$. Since $PP^\top=I_p$,
$$
H'H'^\top=HH^\top.
$$

All pairwise dot products, Euclidean distances, norms and true cosine contrasts of those rows are invariant. Apply the same permutation to every candidate and consensus row and preserve the original assignments and occurrences. Keep reference gene labels fixed. These banks have identical internal geometry with scrambled biological identity.

- Use 1,000 deterministic shared permutation replicates across arms (seed 9 + replicate index), first unrestricted, then matched within discovery-training gene-expression prevalence and variance quantile strata. Record ties and singleton strata. Preserve each program's exact weights and support size; preserve the entire bank Gram matrix for the common-permutation null.
- Re-evaluate Pulver and Dixit endpoints. Compare observed effects with empirical null distributions and report paired effect above null, null quantiles, and one-sided Monte Carlo tail proportions with plus-one correction. A larger raw external score alone may reflect a larger program bank.
- Apply deterministic equal-bank-size sensitivity, using paired repeated subsets of the covered programs with fixed seeds and the minimum eligible size across banks. Preserve full-bank results as primary. Report uncertainty and effect sensitivity to count, sparsity, and retained mass. A common gene permutation is a formal counterexample to any claim that stability or separation alone establishes gene-specific biological realism.
- Separate gene-label scrambling from a second null with independently permuted rows within matched strata; the latter deliberately destroys cross-program geometry. This checks whether the external endpoints respond to both identity and bank structure. Preserve explicit null identities and avoid rerunning NMF.

### BIO-03: Re-express the Dixit comparison

Retain the exact existing signed Spearman matrix plus both mean-z and Welch-t reference signatures. In addition to the positive one-to-one grade, report best per reference, best per program, and equal-bank-size sensitivity; make unmatched reference contributions explicit. Compute a descriptive many-to-many fit of signed state-vs-rest reference contrasts with fixed centered program signatures, using disjoint gene-fold fit/prediction so that additional components cannot win by fitting the same scored genes. Include intercept-only and scrambled-bank controls. Signed state signatures and nonnegative composable programs answer different questions; quantify whether the one-to-one restriction drives the ranking. Treat this as sensitivity on a previously consulted dataset.

## Wave 2 — Independent expression generalization (GPU where efficient)

### BIO-04: Frozen-bank held-out gene prediction

Admit wild-type Dixit as a familiar external population, and sci-Plex or Norman as previously unused validation populations after eligibility checks. Stratify by experimental batch or plate where available. Pin held-out sample/cell IDs before scores are seen. Use a calibration/test split by independent experimental replicate where feasible; with a single replicate, stratify by cell and report the weaker inference scope.

Align all comparable banks to the same shared ordered gene panel. Use matched repeated five-fold gene splits, with each fold's masked coordinates excluded from usage estimation and all hyperparameter fitting on scored cells. Estimate normalization offsets and scales from discovery training or external calibration cells only; compute masked-cell exposure from observed genes to avoid leakage through library totals. Establish a common target expression scale for every bank, independent of threshold-specific clipping. For bank $b$, let $H_b$ be its fixed program matrix, $O$ observed gene indices, $M$ disjoint scored indices. Fit nonnegative usage on observed genes:
$$
\widehat u_{ib}=\arg\min_{u\geq0}\|y_{iO}-u(H_b)_{:O}\|_2^2+\lambda\|u\|_2^2.
$$
Use a single preregistered calibration rule for scale/offset and penalty, applied identically to all banks. Map predictions to the common target expression space and assess $y_{iM}$ using held-out per-cell RMSE, gene-wise correlation and improvement over an external-calibration gene-mean baseline. Compare fixed centered/scale-compatible bases with the same decoder and complexity control; record baseline and null RMSE. Include matched-size gene-permuted banks and fixed low-rank PCA as controls. Record coverage, assay, zero fraction, and fraction of held-out genes eligible. Keep observed and scored axes disjoint in every fold; certify metric arithmetic separately from floating-point solver convergence. Reuse per-dataset alignment and target buffers. Evaluate bank-by-bank with GPU resident matrices, batched inference where numerical parity permits, and no full atlases restored during startup.

### BIO-05: Independent program recovery

Use the existing predeclared complementary restart splits for the leading eligible banks; first report the completed existing split-recovery results across all available arms. Separately train cNMF on external control cells from independent datasets under matched representation and a documented seed/rank policy, once per dataset/configuration rather than for every comparison. Freeze each external bank using internal criteria before any BAMI correspondence score. Align exact gene IDs; report one-to-one positive cosine recovery, directed best-match coverage, bank-size-controlled sensitivity and same gene-permutation nulls. Record independent fit-to-fit variability; avoid using cross-study scores to tune the reference itself. A true held-out external fit tests the hypothesis that reproducibility transfers across experimental populations.

## Wave 3 — Does quality transfer to the actual objective?

### BIO-06: Downstream Hopfield evaluation

Freeze the shortlisted banks from Waves 1–2 before running the identical Hopfield fitting/retrieval protocol. Advance at least a moderate- and high-separation bank if both satisfy prespecified data integrity and meaningful external recovery. Compare equal bank size and full-bank variants, identical seed and capacity, perturbed/unperturbed matched cell assignments, reconstruction on untouched targets, basin recovery under matched noise and interference/cross-talk. Use the existing Hopfield design for its objective and independent measurement split; keep the final confirmation population sealed until the paper's confirmation protocol authorizes it. Synthetic basin tests measure associative-memory behavior; actual held-out cellular response prediction measures biological utility. Include gene-label permutation controls with identical program geometry. A strong artificial-attractor result with weak real-expression performance is evidence for geometry rather than biological realism.

## Integration and decision rule

1. Preserve every outcome at the level of unique bank, dataset, policy, coverage, cell/replicate and fold where applicable. Record expression mass, sparsity, program count, exact artifact identity and source revision.
2. Compare candidate internal metrics (consistency, true separation, positive separation rate, restart coverage, split recovery) with independent outcomes (Pulver coverage/effect above null, external observed-to-masked prediction improvement, cross-study recovery, downstream response prediction). Use Spearman rank association with pairwise bank contrasts and null comparisons. Compute descriptive uncertainty across replicate blocks/folds; related treatment banks share discovery cells and are dependent. Avoid treating bank count as independent biomedical sample size. Report results per study before any aggregate.
3. A proposed quality surrogate succeeds only if it predicts external held-out performance beyond simple support/size/mass baselines across eligible studies, with consistent direction and useful effect above matched nulls. A score invariant to gene scrambling alone establishes geometry. A biological endpoint sensitive to the same scrambling establishes gene-specific evidence within the scope of that assay.
4. Retain the Pareto frontier of internal reproducibility, cross-study predictive fidelity, biological correspondence and downstream utility. Report effect sizes and uncertainty. If the data leave an ordering ambiguous, keep the competing banks rather than fabricate a definitive winner.
5. Include the complete original threshold trajectory and all failed eligibility cases. Separate previously consulted Dixit/Pulver exploratory comparisons from untouched external validation. The new test assesses generalization, while prior explored sources provide useful calibration.

## Execution gates

- Use task-specific checkout and branch; reuse current published VIPER artifacts, loading lazily on demand. Authenticate producing manifests and content identities before starting. The relevant scoring/threshold implementations currently live in the worker branches; integrate only reviewed source, preserving their exact revision lineage. Source and dependency checks precede launch.
- Author a VIPER experiment per coherent wave with build/diagnostic stages, explicit input/output bindings and typed metrics. Reuse the existing Lean cosine, mean and RMSE specifications. Add tie-aware exact rational AUC, null-tail proportion, matching coverage and held-out metric specifications where absent. Use `metrics.compile_many`, preserve verification scope, and distinguish descriptive floating-point inference from exact certified arithmetic. Review finite-precision inference parity and avoid claiming biomedical validity from arithmetic certification.
- Ruff and Pyrefly each changed file, focused tests for coordinate identity, masking leakage, null invariants, tie handling and empty groups. Commit and push exact source before any experiment launch. Log stage and dataset progress. Queue independent Wave 1 diagnostics concurrently with Wave 2 dataset admission/download; use bounded jobs and avoid duplicating NMF fits. Use a persistent VM job queue with fail-fast validation, distinct per-run receipts and end-of-run publication checks.
- Populate individual experiment journals after verified execution, with one producing Run ID, full input/output provenance, formulas and uncertainty. Validate journal math before committing. Preserve complete inventories and small summaries in Git; publish data artifacts through VIPER. Continue independently of laptop connection once a direct VM connector is available.
