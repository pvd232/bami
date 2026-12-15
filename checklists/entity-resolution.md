# BAMI and VIPER · Verified Program Comparisons

## Terminal outcome

Open the frozen BAMI fit, select retained centers **13 and 15**, evaluate `cosine_similarity` and reload a diagnostic field linked to its exact measurement. The evidence must identify the original fit, lookup rule, ordered keys and both executions. Reversing the keys in both receipts must fail before any numerical comparison. The [contract](../contracts/entity-resolution.md) defines this guarantee.

## How to resume

Follow the current block in the generated section. Work one block at a time in the named repository. The [workspace](entity-resolution.toml) owns requirement placement and executable bindings. The [contract package](../contracts/entity-resolution.toml) owns the implementation sequence, test names and rejection conditions. The [first plan](../plans/entity-resolution/ER-PB-01/plan.toml) binds its complete proposed files, baseline and exact gate.

A passing isolated candidate opens review. The author reviews the difference, applies the approved edit and retains the tested commit. An independent review checks the implementation, documentation and frozen behavior. Advance after the corresponding receipts verify. Keep the implementation branch and its upstream at the same accepted revision. Recompile and publish the generated views and current state with the receipt last. A green test in isolation never closes a block.

## Baseline and ownership

| Evidence | Verified fact | Consequence |
|---|---|---|
| [BAMI 8f74a5d](https://github.com/pvd232/bami/tree/8f74a5d2afc65654717f562c99d353a5fc244d35) | The [producer](../src/bami/data/control_programs.py) retains IDs, weights and gene order. [Diagnostics](../src/bami/diagnostics/control_programs.py) decode the file locally. | Extend the saved-fit path. Keep the training code and source evidence intact. |
| [VIPER b127d38](https://github.com/pvd232/viper/tree/b127d38ced6b1a97824ce7a1094bd2cf4e0a24f2) | Loader identity and worker receipts exist. Recomputed metrics expect one scalar per stage and metric. | Extend the existing loader, binding and receipt paths. Reconcile local drafts before working on VIPER. |
| [Local candidate check](../evidence/entity-resolution/ER-PB-01/local-gate-35b0a376.json) | Local commit `3273657` contains the same two files checked by Pyrefly, nine pytest cases, documentation validation and both Ruff checks. | The separate publication step is required to open formal review. Use the generated state below to resume. |
| [Fit inventory check](../evidence/entity-resolution/ER-PB-01/fit-check.json) | A 4,863,170-byte NPZ matched the saved inventory. Each of 19 centers preserved all 2,000 weights and ordered IDs in the first candidate. | Use rows 7 and 8 for the numerical baseline. This local check carries no VIPER verification status. |
| [Lean model](../contracts/entity-resolution/Resolution.lean) | Lean 4.28.0 checked three proofs without additional axioms. | Implementation checks must establish the premises on actual data. |

Coordination stays in private BAMI. Keep local data, run credentials and private paths out of the public VIPER repository. The workspace binds the local macOS checkouts. On another host, record a workspace revision with its actual repositories and executables before running a candidate. A workspace change requires fresh evidence for affected gates.

## Coverage and current evidence

One contract spans phases 1–7. Its eight design requirements and one end-to-end case each appear once below. The compiler derives all progress and dependency states.

<!-- contract-protocol:generated:start -->
**Resume here:** [Resume at ER-PB-01](../contracts/entity-resolution.md#er-pb-01)


### Phase 1: Gene program value

| Requirement | Status | Contract | PairBlocks | Dependencies |
|---|---|---|---|---|
| <nobr><code>ER-04</code></nobr> | in_progress | [entity-resolution](../contracts/entity-resolution.md#er-04) | <nobr><code>ER-PB-01</code></nobr> | None |

### Phase 2: Fit interpretation

| Requirement | Status | Contract | PairBlocks | Dependencies |
|---|---|---|---|---|
| <nobr><code>ER-02</code></nobr> | planned | [entity-resolution](../contracts/entity-resolution.md#er-02) | <nobr><code>ER-PB-02</code></nobr> | <nobr><code>ER-04</code></nobr> |

### Phase 3: Verified selection

| Requirement | Status | Contract | PairBlocks | Dependencies |
|---|---|---|---|---|
| <nobr><code>ER-01</code></nobr> | planned | [entity-resolution](../contracts/entity-resolution.md#er-01) | <nobr><code>ER-PB-03</code></nobr> | <nobr><code>ER-02</code></nobr> |
| <nobr><code>ER-03</code></nobr> | planned | [entity-resolution](../contracts/entity-resolution.md#er-03) | <nobr><code>ER-PB-03</code></nobr> | <nobr><code>ER-02</code></nobr> |

### Phase 4: Mandatory signatures

| Requirement | Status | Contract | PairBlocks | Dependencies |
|---|---|---|---|---|
| <nobr><code>ER-05</code></nobr> | planned | [entity-resolution](../contracts/entity-resolution.md#er-05) | <nobr><code>ER-PB-04</code></nobr> | <nobr><code>ER-01</code></nobr>, <nobr><code>ER-03</code></nobr> |

### Phase 5: Bound measurements

| Requirement | Status | Contract | PairBlocks | Dependencies |
|---|---|---|---|---|
| <nobr><code>ER-06</code></nobr> | planned | [entity-resolution](../contracts/entity-resolution.md#er-06) | <nobr><code>ER-PB-05</code></nobr> | <nobr><code>ER-05</code></nobr> |

### Phase 6: Independent verification

| Requirement | Status | Contract | PairBlocks | Dependencies |
|---|---|---|---|---|
| <nobr><code>ER-07</code></nobr> | planned | [entity-resolution](../contracts/entity-resolution.md#er-07) | <nobr><code>ER-PB-06</code></nobr> | <nobr><code>ER-06</code></nobr> |
| <nobr><code>ER-08</code></nobr> | planned | [entity-resolution](../contracts/entity-resolution.md#er-08) | <nobr><code>ER-PB-06</code></nobr> | <nobr><code>ER-06</code></nobr> |

### Phase 7: Saved-fit diagnostic

| Requirement | Status | Contract | PairBlocks | Dependencies |
|---|---|---|---|---|
| <nobr><code>ER-AC-01</code></nobr> | planned | [entity-resolution](../contracts/entity-resolution.md#er-ac-01) | <nobr><code>ER-PB-07</code></nobr> | <nobr><code>ER-07</code></nobr>, <nobr><code>ER-08</code></nobr> |
<!-- contract-protocol:generated:end -->

## Phase gates and commit boundaries

Each phase has one implementation commit after a passing candidate and human review. Run the focused command from the named repository with its environment active. Future tests are required deliverables of their owning blocks. Type-check first, then run the observing tests. Discover Python modules under each declared source and test root, require descriptions for definitions and schema fields, and review their accuracy. Finish with Ruff formatting and lint checks. Use the full current plan for the exact gate.

### 1. Gene program value

**ER-PB-01 · BAMI** · Entry block · ER-04

Context: The fit preserves unnormalized centers. Its computational value must retain the stored scale and coordinate order even if the source array later changes.

Represent one program as an ordinary typed value with an ordered gene axis and an immutable copy of the stored weights. Begin in `src/bami/programs/__init__.py`.

```bash
python -m pytest -q tests/programs/test_gene_program.py
```

**Commit** — Add a validated center value and focused tests.

### 2. Fit interpretation

**ER-PB-02 · BAMI** · After ER-PB-01 · ER-02

Context: The existing diagnostic decodes arrays before looping over retained IDs. A typed bank exposes the axes once, ready for controlled selection.

Declare the NPZ key, shared gene axis and row-aligned weights on the BAMI side and check their shapes at the source. Begin in `src/bami/programs/bank.py`.

```bash
python -m pytest -q tests/programs/test_bank.py
```

**Commit** — Expose the keyed bank and its shape checks.

### 3. Verified selection

**ER-PB-03 · VIPER** · After ER-PB-02 · ER-01, ER-03

Context: The current loader establishes loadability. Use declared columns, an injective index and a source-bound interpretation to establish the requested view.

Freeze the decoder and field selection on the output, validate a key index once per immutable bank in each worker and resolve ordered views. Begin in `src/viper/outputs.py`.

```bash
python -m pytest -q tests/test_entity_resolution.py
```

**Commit** — Select verified entity rows through the artifact loader.

### 4. Mandatory signatures

**ER-PB-04 · VIPER** · After ER-PB-03 · ER-05

Context: Both roles accept the same Python type. Their names and positions must survive plan construction. Migrate all declarations and update the API examples together.

Derive the two typed cosine roles at authoring, freeze them and reject incomplete or ambiguous declarations. Begin in `src/viper/metrics.py`.

```bash
python -m pytest -q tests/test_metric_signature.py
```

**Commit** — Require frozen metric signatures throughout authoring and verification.

### 5. Bound measurements

**ER-PB-05 · VIPER** · After ER-PB-04 · ER-06

Context: The current receipt address collapses repeated calls. Distinguish equal scores by invocation, ordered bindings and original producer. Exercise two pairs in the same stage.

Carry the expected role assignments into the metric worker, measurement, receipt and diagnostic evidence lookup. Begin in `src/viper/metrics.py`.

```bash
python -m pytest -q tests/test_bound_measurement.py
```

**Commit** — Retain per-invocation entity evidence through reuse.

### 6. Independent verification

**ER-PB-06 · VIPER** · After ER-PB-05 · ER-07, ER-08

Context: Two workers can agree on the same incorrect pair. Rebuild the expected roles from the diagnostic declaration, fail mismatches and check undefined cases before comparing scalars.

Separate undefined cases from errors and check source, interpretation and ordered assignments before comparing results. Begin in `src/viper/_verification/metrics.py`.

```bash
python -m pytest -q tests/test_bound_verification.py
```

**Commit** — Check assignment and outcome agreement before comparison.

### 7. Saved-fit diagnostic

**ER-PB-07 · BAMI** · After ER-PB-06 · ER-AC-01

Context: The deployed BAMI dependency predates this contract. Use the exact tested VIPER revision in an isolated integration environment, verify the saved fit and confirm the field from a fresh reader.

Run one center comparison from the existing fit, reload its diagnostic field and trace both roles to their saved evidence. Begin in `src/bami/diagnostics/control_programs.py`.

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

Require the original source, the two independent bindings, a comparator pass at absolute tolerance 1e-12, the reloaded field, and a rejected equal-score substitution. Preserve the tested revisions, test results and reviewed diffs. Close only when the compiler reports all seven blocks and their requirements complete.

## Owner actions and scope

| Owner | First use | Action |
|---|---|---|
| Researcher | Every review | Inspect the linked candidate, approve or return specific changes and apply the agreed files in the working checkout. |
| VIPER maintainer | Phase 3 | Preserve existing work in progress. Resolve draft signature and diagnostic changes against the reviewed source before freezing that baseline. |
| BAMI maintainer | Phase 7 | Provide the verified original run and approved VIPER build to the offline integration gate. Keep data out of Git. |

Deferred work includes new release publication, training, a second download, experimental benchmarks, general visualization stages, automatic journal prose, further diagnostic families and Lean proofs beyond the selection contract. The final path needs the saved fit and evidence only.
