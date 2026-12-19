# cNMF ablation execution checklist

Revision 1 · 2026-12-19 · Proposed · execution_mode = "relaxed"

[Contract](../contracts/cnmf-ablation.md) · [Experiment journal](../experiments/cnmf_ablation/JOURNAL.md). No requirement is closed. Experiments and result release require approval of the protocol.

| Requirement | Depends on | Observing checks and evidence | State |
|---|---|---|---|
| [CNMF-00 — Freeze evidence and inputs](../contracts/cnmf-ablation.md#cnmf-00--freeze-evidence-and-inputs) | — | Input and split manifest, source pins, historical replay, current full-pair metrics and lineage; formal input/selection proposition and rejection fixtures | Open |
| [CNMF-01 — Density filtering × restart coverage](../contracts/cnmf-ablation.md#cnmf-01--density-filtering--restart-coverage) | CNMF-00 | Four arms on authenticated banks, neighbor/square-root/threshold proofs, counts, exact full populations, recovery and fidelity | Open |
| [CNMF-02 — Library size × log1p × variance scaling](../contracts/cnmf-ablation.md#cnmf-02--library-size--log1p--variance-scaling) | CNMF-00; CNMF-01 provisional policy before interpretation | Eight paired banks, transform and objective weighting proofs, numerical correspondence, factorial endpoint results | Open |
| [CNMF-03 — Nuisance regression and nonnegative transformation](../contracts/cnmf-ablation.md#cnmf-03--nuisance-regression-and-nonnegative-transformation) | CNMF-02 | Untreated plus four adjusted arms per selected representation, coefficient/offset provenance, nonnegativity/intercept/contrast proofs, nuisance/fidelity effects | Open |
| [CNMF-04 — Program regularization](../contracts/cnmf-ablation.md#cnmf-04--program-regularization) | CNMF-02, CNMF-03 | Three penalty levels within each finalist, objective/rescaling proof, factor bounds/convergence and metrics | Open |
| [CNMF-05 — Consensus aggregation](../contracts/cnmf-ablation.md#cnmf-05--consensus-aggregation) | CNMF-01, finalist banks | Mean, median and restart-balanced proofs, fixed memberships, center recovery and fixed-basis refit; optional decision | Open |
| [CNMF-06 — Confirm and freeze the memory representation](../contracts/cnmf-ablation.md#cnmf-06--confirm-and-freeze-the-memory-representation) | CNMF-01–04; CNMF-05 if adopted | Disjoint confirmation controls, frozen selection rule, seed/batch records, complete split inventory and actual independent outcomes, final bank manifest | Open |
| [CNMF-07 — Handoff to the Hopfield paper](../contracts/cnmf-ablation.md#cnmf-07--handoff-to-the-hopfield-paper) | CNMF-06 | Authenticate frozen bank/axes, model query/target/split definition, paper outline and evidence; approved model-specific contract before implementation | Open |

[Execution tranches and per-experiment journals](../experiments/cnmf_ablation/EXECUTION_PLAN.md). The historical remove-intercept/clip pilot is the first comparison; all requirement states remain open until their respective evidence gates hold.

## Dependency order

1. Approve journal/contract, freeze data and metric evidence; establish discovery vs confirmation split.
2. Reuse banks for filter factorial; retain provisional policy and controls.
3. Run eight input transformations with nuisance/penalty disabled.
4. Run nuisance factorial including untreated on leading representation(s).
5. Cross penalty levels with finalists; aggregate and assess independent recovery using saved banks.
6. Freeze selection/confirmation criteria before opening held-out data; repeat independent confirmation; escalate focused rank sensitivity if required.
7. Freeze program bank for Hopfield modeling. Define actual model before opening new architectural experiments.

## Closure record

For each ID append: approved requirement revision; owner and implementing path; Lean proposition/theorem, module, trusted premises, source/toolchain fingerprint and axiom audit; theorem build/replay command; production correspondence and positive/rejection checks; resolved VIPER run/stage/field and input identity; result, quantifiers/denominator, uncertainty/limitations, reviewer decision, evidence link. Keep failed and unresolved rows open with reason. Archive full banks in VIPER rather than Git; commit immutable references and journal interpretation. Limit recertification to affected historical computations.
