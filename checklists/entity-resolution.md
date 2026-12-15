# BAMI and VIPER · Verified Program Comparisons

## Terminal outcome

Open the frozen BAMI fit, select retained centers **13 and 15**, evaluate `cosine_similarity` and reload a diagnostic field linked to its exact measurement. The evidence must identify the original fit, lookup rule, ordered keys and both executions. Reversing the keys in both receipts must fail before any numerical comparison. The [contract](../contracts/entity-resolution.md) defines this guarantee.

## Current review

**ER-PB-04 · Mandatory signatures (in review).** ER-PB-01 through 03 are complete. [BAMI #6](https://github.com/pvd232/bami/pull/6) supplied the decoder and [VIPER #53](https://github.com/pvd232/viper/pull/53) installed verified resolution. [VIPER #54](https://github.com/pvd232/viper/pull/54) at `046eb0a` freezes argument order, the concrete input class, the scalar result and the joint key rule. Review [MetricSignature.lean](https://github.com/pvd232/viper/blob/046eb0a7df24cc89e31149c1f061e97cb38776c3/lean/MetricSignature.lean) and the [signature tests](https://github.com/pvd232/viper/blob/046eb0a7df24cc89e31149c1f061e97cb38776c3/tests/test_metric_signature.py) together.

**Next is ER-PB-05.** Check the exact objects observed by the verifier at metric entry and preserve the identity of each invocation through reload and reuse. ER-PB-06 checks independent verification and outcomes. ER-PB-07 closes the contract with the saved fit.

## What the six results establish

The [approved design](../contracts/entity-resolution/D2.md) and [executable Lean declarations and examples](../contracts/entity-resolution/PairBlocks.lean) define the model. The [acceptance criteria](../contracts/entity-resolution.toml) name the runtime tests for each premise. The [workspace](entity-resolution.toml) places those requirements in order.

| Result | Lean statement | What an implementation must demonstrate |
|---|---|---|
| 1. Resolution | [`contract_iff`](../contracts/entity-resolution/Resolution.lean) | ER-PB-03. Soundness, completeness and uniqueness refer to the source relation. An index alone cannot establish the returned bits. |
| 2. Index uniqueness | [`IndexOK` and `rows_unique`](../contracts/entity-resolution/Resolution.lean) | ER-PB-02 and 03. Admit all keys before building an index. Check both directions against source rows, including unused rows. Distinct keys may have equal payloads. |
| 3. Certificates | [`Table.verify_iff`](../contracts/entity-resolution/Artifact/Keyed.lean) | ER-PB-03. A valid witness exists exactly for a supported outcome. Check the supplied witness. A miss must cover the entire key column. |
| 4. Source fidelity | [`exact_source` and `batch_source`](../contracts/entity-resolution/Profiles/ControlFit.lean) | ER-PB-01 through 03. Faithful decoding and observation connect ordered gene IDs and every original binary32 word to a specific row. |
| 5. Full lookup | [`covers_iff_contract`](../contracts/entity-resolution/Artifact/Coverage.lean) | ER-PB-03 and 07. For checked observations and an exact source domain, coverage is necessary and sufficient for the lookup built by `collected`. Two certified selections suffice for a two-role request. |
| 6. Parameter entry | [`entry_iff`](../contracts/entity-resolution/Delivery.lean) and [`entry_iff_wire`](../contracts/entity-resolution/Bridge.lean) | ER-PB-04 and 05. Require the actual batch, eligible ordered roles and the exact ordered projection. ER-PB-06 and 07 test execution history and numerical acceptance separately. |

[**Bami.entry_exact_source**](../contracts/entity-resolution/PairBlocks.lean) composes results 4 and 6. At a successful modeled entry every supplied row contains the claimed key and original weight words, and each argument has the original gene axis. Python must establish that the source, argument observations and entry correspond to the model.

Run the following from the private coordination checkout when the model or its bindings change. Reuse the result for identical inputs.

```bash
cd contracts/entity-resolution
shasum -a 256 -c SHA256SUMS
lake build
lake env lean -DwarningAsError=true PairBlocks.lean
lake env leanchecker -v Resolution Artifact Profiles.ControlFit Wire WireProof Delivery Examples Bridge Probe
```

## Baseline and ownership

| Evidence | Verified fact | Consequence |
|---|---|---|
| [BAMI 43cc95b](https://github.com/pvd232/bami/tree/43cc95ba7997d4a9e5b4836b8a94949f8daadf31) | The [producer](../src/bami/data/control_programs.py) retains IDs, weights and gene order. [Diagnostics](../src/bami/diagnostics/control_programs.py) decode the file locally. | Extend the saved-fit path. Keep the training code and source evidence intact. |
| [VIPER b127d38](https://github.com/pvd232/viper/tree/b127d38ced6b1a97824ce7a1094bd2cf4e0a24f2) | Loader identity and worker receipts exist. Recomputed metrics expect one scalar per stage and metric. | Extend the existing loader, binding and receipt paths. Reconcile local drafts before working on VIPER. |
| [Superseded candidate](../evidence/entity-resolution/ER-PB-01/candidate-35b0a376/plan.toml) and [local check](../evidence/entity-resolution/ER-PB-01/local-gate-35b0a376.json) | The published package candidate `3273657` passed nine pytest cases, Pyrefly, documentation validation and both Ruff checks in isolation. | Use the accepted module and its own gate receipt for ER-04. |
| [Fit inventory check](../evidence/entity-resolution/ER-PB-01/fit-check.json) | A 4,863,170-byte NPZ matched the saved inventory. Each of 19 centers preserved all 2,000 weights and ordered IDs in the first candidate. | Use rows 7 and 8 for the numerical baseline. This local check carries no VIPER verification status. |
| [Lean model](../contracts/entity-resolution/PairBlocks.lean) | Lean 4.28.0 checked the D2 modules and the specialized entry theorem. | Implementation checks must establish the premises on actual data. |

Coordination stays in private BAMI. Keep local data, run credentials and private paths out of the public VIPER repository. Use an isolated checkout and record the tested revision and environment with each substantive change.

## Coverage and current evidence

| Block | Obligations | Status | Evidence or remaining test |
|---|---|---|---|
| [ER-PB-01](#1-gene-program-value) | ER-04 | Complete | [Immutable gene program](https://github.com/pvd232/bami/pull/5) |
| [ER-PB-02](#2-fit-interpretation) | ER-02 | Complete | [Admitted bank](https://github.com/pvd232/bami/pull/6) |
| [ER-PB-03](#3-verified-selection) | ER-01, ER-03 | Complete | [VIPER #53](https://github.com/pvd232/viper/pull/53) verifies keyed selections and complete lookup claims separately. |
| [ER-PB-04](#4-mandatory-signatures) | ER-05 | In review | [VIPER #54](https://github.com/pvd232/viper/pull/54) checks ordered roles and the joint rule. |
| [ER-PB-05](#5-bound-measurements) | ER-06 | Next | Prove correspondence at entry and retain each original invocation. |
| [ER-PB-06](#6-independent-verification) | ER-07, ER-08 | Planned | Reject invalid bindings before comparing values. Distinguish undefined results from failures. |
| [ER-PB-07](#7-saved-fit-diagnostic) | ER-AC-01 | Planned | Reload the saved pair. Separately certify all 19 keys and reject one omission. |

The [earlier generated checklist](https://github.com/pvd232/bami/blob/583b0283853d526f85b05eec0faae5fbad505c0c/checklists/entity-resolution.md) preserves the original review history.

## Implementation and acceptance tests

Review one coherent change per PR. Run the affected tests, type checks and lint checks, replay changed proofs and use parallel CI for broader coverage. Keep human review for substantive changes. The requirements and executable checks below remain in force.

### 1. Gene program value

**ER-PB-01 · BAMI** · Entry block · ER-04

**ER-VR-04 · Representation.** [`Delivery.Call.preparable`](../contracts/entity-resolution/Delivery.lean) assumes that each supported value has a faithful realization. `test_preserve_center` and `test_reject_invalid_center` exercise that premise for `GeneProgram`. Check the observed ordered gene tuple and the exact binary32 words after source and array-header mutations, including both signs of zero. The [published gate](../evidence/entity-resolution/ER-PB-01/gate-4eaa0110.json) and [installed review](../evidence/entity-resolution/ER-PB-01/implementation-review-b283341.json) cover the value alone.

```bash
python -m pytest -q tests/programs/test_gene_program.py
```

**Commit** — Add a validated center value and focused tests.

### 2. Fit interpretation

**ER-PB-02 · BAMI** · After ER-PB-01 · ER-02

**ER-VR-02 · Decode before selection.** Implement `GeneProgramBank` beside `GeneProgram`. [`validate_iff` and `admit_iff`](../contracts/entity-resolution/Profiles/ControlFit.lean) concern decoded values. In `test_decode_sparse_bank`, use keys `[15, 13]`, genes `["B", "A"]` and unequal rows. Compare every row to the original NPZ without casts, scaling or sorting. Preserve the shared axis and signed zeros.

In `test_reject_misaligned_bank`, reject missing fields, wrong dtypes or ranks, either axis mismatch, empty or duplicate IDs, negative keys and a nonfinite word in an unused row. Reject duplicate keys even for identical payloads, before constructing a dictionary. BAMI supplies the faithful decoder. VIPER owns selection.

```bash
python -m pytest -q tests/programs/test_bank.py
```

**Commit** — Expose the keyed bank and its shape checks.

### 3. Verified selection

**ER-PB-03 · VIPER** · After ER-PB-02 · ER-01, ER-03

**ER-VR-01 · Row certificate.** [`Table.relates` and `verify_iff`](../contracts/entity-resolution/Artifact/Keyed.lean) compare a proposal directly with the admitted source. `test_resolve_unique_row` checks both directions of `IndexOK`. `test_reject_false_selection` must detect a wrong witness, a reversed axis, a zero vector substituted for a nonzero row, a changed bit and false absence. A missing required value prevents invocation.

**ER-VR-03 · Cache scope.** In `test_reuse_index_within_worker` and `test_reject_stale_index`, change the worker, producer, interpretation or mutable buffer and observe invalidation. Reuse requires a stable admitted source. A complete lookup must satisfy [`covers_iff_contract`](../contracts/entity-resolution/Artifact/Coverage.lean) separately.

```bash
python -m pytest -q tests/test_entity_resolution.py
```

**Commit** — Select verified entity rows through the artifact loader.

### 4. Mandatory signatures

**ER-PB-04 · VIPER** · After ER-PB-03 · ER-05

In [MetricSignature.lean](https://github.com/pvd232/viper/blob/046eb0a7df24cc89e31149c1f061e97cb38776c3/lean/MetricSignature.lean), `eligible_iff` relates the role and key check to `Delivery.Call.Eligible`. `authorization_iff` additionally requires a matching callable, successful batch verification and an exact projection of the observed arguments. The Python handoff of those objects remains an ER-PB-05 obligation.

**ER-VR-05 · Eligibility.** [`Signature.correct` and `Call.Eligible`](../contracts/entity-resolution/Delivery.lean) require the ordered names and the joint predicate. `test_derive_ordered_roles` must inspect the pinned callable and round-trip the real parameter order and types. `test_reject_incomplete_signature` must reject ambiguity, unsupported call conventions and a joint constraint violation even when each argument passes individually. Test both alias policies.

```bash
python -m pytest -q tests/test_metric_signature.py
```

**Commit** — Require frozen metric signatures throughout authoring and verification.

### 5. Bound measurements

**ER-PB-05 · VIPER** · After ER-PB-04 · ER-06

**ER-VR-06 · Actual entry.** [`entry_iff_wire`](../contracts/entity-resolution/Bridge.lean), [`Probe.bound`](../contracts/entity-resolution/Probe.lean) and [`entry_sound`](../contracts/entity-resolution/Delivery.lean) require correspondence between the actual observations, witnesses, scopes and decoded request. Observe one private ordered tuple and call the pinned metric with those same stable objects. The theorem uses equality of the ordered projection. Reference identity is the Python mechanism we chose.

Instrument `test_roundtrip_bound_measurements` with distinguishable objects and an asymmetric probe. Check identity, position and contents at entry. In `test_reject_duplicate_invocation`, include an unsafe second projection, a stale nonce, malformed frame, timeout and wrong witness. Failed checks must yield zero entries. Preserve distinct original occurrences through reuse.

```bash
python -m pytest -q tests/test_bound_measurement.py
```

**Commit** — Retain per-invocation entity evidence through reuse.

### 6. Independent verification

**ER-PB-06 · VIPER** · After ER-PB-05 · ER-07, ER-08

**ER-VR-07 · Outcomes.** [`Call.rejected`](../contracts/entity-resolution/Delivery.lean) rules out modeled entry on failure. `test_zero_norm_reason` and `test_reject_failure_as_undefined` distinguish an aligned zero norm from failed admission, missing keys or a worker error.

**ER-VR-08 · Comparison.** [`Checker.agree`](../contracts/entity-resolution/Artifact/Batch.lean) gives equal ordered observations only after validating both batches against the same independently determined source and request. `test_verify_expected_binding` must also establish separate authorized executions, occurrence ownership and payload identity live and on reload. `test_reject_same_score_wrong_binding` requires zero comparator calls for a reversed or substituted binding, including two matching wrong receipts.

```bash
python -m pytest -q tests/test_bound_verification.py
```

**Commit** — Check assignment and outcome agreement before comparison.

### 7. Saved-fit diagnostic

**ER-PB-07 · BAMI** · After ER-PB-06 · ER-AC-01

**ER-VR-AC-01 · Two different claims.** In `test_saved_center_cosine`, first check both [source rows at entry](../contracts/entity-resolution/PairBlocks.lean) for IDs 13 and 15, at rows 7 and 8. Compare the resulting cosine with 0.8998083548180011 to absolute tolerance 1e-12 and reload the exact original occurrence. `test_reject_wrong_component` must reject an equal-score substitution.

Separately certify the lookup built from all 19 checked observations using the original key column as the domain. Omit one supported key and require [coverage](../contracts/entity-resolution/Artifact/Coverage.lean) to fail. The two-role comparison remains valid on its own scope. The entry proof ends at parameter binding. Numerical correctness and storage require runtime evidence.

```bash
BAMI_SAVED_RUN="${BAMI_SAVED_RUN:?Set the recovered run root}" python -m pytest -q tests/programs/test_bound_cosine.py
```

**Commit** — Bind a saved-fit comparison to a verifiable diagnostic field.

## Integration gate

On the verified VIPER integration revision run `make check` in its activated environment. In an isolated BAMI environment install that revision and verify the import location before the final check. Use the recovered run directory containing `gpu/experiments` and `stages`. Phase 7 must fail explicitly on missing input, a digest mismatch, a skipped saved-run case or an unresolved receipt. The offline fit alone establishes a numeric reference. Reconstruct original producer evidence from the immutable run and its authorized store if the local recovery copy lacks metadata.

```bash
export BAMI_SAVED_RUN="${BAMI_SAVED_RUN:?Set the recovered run root}"
test -s "$BAMI_SAVED_RUN/stages/fit_control_programs/control_programs/control_programs.npz" &&
python -m pytest -q tests/programs/test_bound_cosine.py &&
python -m pytest -q tests
```

Require the original source, the two independent bindings, a comparator pass at absolute tolerance 1e-12, the reloaded field, and a rejected equal-score substitution. Preserve the tested revisions, test results and reviewed diffs. Close only after all seven blocks meet their acceptance criteria and the integrated path passes human review.

## Owner actions and scope

| Owner | First use | Action |
|---|---|---|
| Researcher | Every review | Inspect the linked candidate, approve or return specific changes and apply the agreed files in the working checkout. |
| VIPER maintainer | Phase 3 | Preserve existing work in progress. Resolve draft signature and diagnostic changes against the reviewed source before freezing that baseline. |
| BAMI maintainer | Phase 7 | Provide the verified original run and approved VIPER build to the offline integration gate. Keep data out of Git. |

Deferred work includes new release publication, training, a second download, experimental benchmarks, general visualization stages, automatic journal prose, further diagnostic families and formalization of numerical accuracy beyond metric entry. The final path needs the saved fit and evidence only.
