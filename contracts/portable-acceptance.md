# BAMI scientific acceptance

## 1. Status

v4.1 adds [Lean certification](#lean-certification) to the reviewed v4 specification. Proofs and runtime results remain open.

**Private review draft** · `execution_mode = "formal"`

[Scientific baseline](portable-metrics.md) · [Typed requirements](portable-acceptance.toml) · [Formal checklist](../checklists/portable-acceptance.md)

This is the private application companion to VIPER's portable compiler. It preserves the original PM-05 and PM-09 criteria and adds independently assigned requirements. Use the original [placement rules](../checklists/portable-metrics.md#where-files-go) and preserve historical receipts. The stricter overnight review governs this candidate. The typed IDs BAMI-PM-05 and BAMI-PM-09 identify the application side of the existing steps.

| ID | Implementation obligation | Lean target | Verifiers |
|---|---|---|---|
| <a id="bami-pm-05"></a><nobr><code>BAMI-PM-05</code></nobr> | Select and authenticate all original candidates | [`Bami.Certification.Selection.groups_complete`](#lean-certification) | VR-GROUPS |
| <a id="bami-ref-01"></a><nobr><code>BAMI-REF-01</code></nobr> | Compute the independent reference | [`Bami.Certification.Reference.independent_reference`](#lean-certification) | VR-ORACLE |
| <a id="bami-cse-01"></a><nobr><code>BAMI-CSE-01</code></nobr> | Check work shared across program pairs | [`Bami.Certification.Selection.panel_counts`](#lean-certification) | VR-COUNTS |
| <a id="bami-pm-09"></a><nobr><code>BAMI-PM-09</code></nobr> | Reproduce the saved-fit table on both CPU hosts | [`Bami.Certification.Reference.panel_reconstructed`](#lean-certification) | VR-TABLE |
| <a id="bami-gpu-01"></a><nobr><code>BAMI-GPU-01</code></nobr> | Demonstrate both acceleration paths on the frozen panel | [`Bami.Certification.Panel.panel_device_checked`](#lean-certification) | VR-PANEL |
| <a id="report-01"></a><nobr><code>REPORT-01</code></nobr> | Regenerate diagnostics, tables and charts | [`Bami.Certification.Report.report_lineage`](#lean-certification) | VR-REPORT |
| <a id="bami-perf-01"></a><nobr><code>BAMI-PERF-01</code></nobr> | Lock the original service and native numerical baselines | [`Bami.Certification.Benchmark.anchors_complete`](#lean-certification) | VR-ANCHORS |
| <a id="bami-perf-02"></a><nobr><code>BAMI-PERF-02</code></nobr> | Audit every performance and scientific outcome after tuning | [`Bami.Certification.Benchmark.holdout_decision_iff`](#lean-certification) | VR-HOLDOUT |

## 2. Claim

A reader can recover every candidate, every numerical field, every classification and every chart point from the pinned fit and the accepted records. Require separate evidence for GPU execution, exact arithmetic and report construction. The numerical guarantee covers checked data underlying each visualization. Font rasterization and layout lie outside it.

## 3. Models

Use the definitions, source paths, digests and indexing of the [pinned application contract](portable-metrics.md) at `dbd79e21bd474fd5ca21fa328fd8093a98c864e3`. The executable application baseline is `ad46ba5c1d91aa5bb7ed53f2ceb1b1a39af73ee9`. The original fit is run `01M9T4BSFRVMK5YZMV0935DDT6`, attempt 1. Each row key consists of the two ordered program identifiers and two increasing one-based restarts. Retain source indices separately.

For a pair of programs, the four groups are the matching rows at the first and second restart. Denote their unchanged arithmetic means by a, b, c and d. Compare (a·c + b·d)/2 with (a·d + b·c)/2. A positive exact difference favors the original assignment. Preserve these ordered fields.

`a_r_a_s`, `b_r_b_s`, `a_r_b_s`, `b_r_a_s`, `same`, `swapped`, `same_minus_swapped`

## 4. Execution

W3 uses the same metric API as an ordinary application. The application adapter identifies groups by fit, label and restart. VIPER verifies every binding. Submit the full authorized list to the diagnostic workload interface. Each worker constructs its own graph. Exercise direct score and complete diagnostic requests independently. Require original expressions before optimization, separate proof of any replacement, exact classification and one final rounding per field.

## 5. Persisted evidence

Record commit IDs, contract hashes, executable versions, proof and checker digests, host and device, input identities, per-worker traces, output digests, counters, commands and reload receipts. Keep PM-05 and PM-09 manifests under `evidence/portable-metrics/<step>/<run-id>/`. Use `evidence/portable-acceptance/<step>/<run-id>/` for the new checks. Store large outputs in versioned VIPER storage and reports in `reports/`. Keep all private data inside the existing authorization.

## 6. Verification

Compare each complete original request and response against independent enumeration and exact arithmetic. Recheck receipt contents against the frozen source and candidate. Reject missing evidence, silent native substitutions, changed data or digest mismatches. A native value may appear with a reason in the separate mixed-report test. It cannot satisfy a certified fixture.

<a id="lean-certification"></a>

### Lean certification for every requirement

The table in section 1 links each requirement to its Lean 4.37.0 target. Find the same name under **Verification rules** in section 11. Its last acceptance condition gives the proposition, the production check and the premise categories. All targets are open until proved and replayed. The targets describe work to implement. This amendment grants no implementation credit.

#### What must be proved

For each ID, prove the complete English claim over its entire stated domain together with every condition of every listed rule. The short proposition identifies the central result. Include all original quantifiers, alternatives, exceptions, permissions, failures, ordering and required outcomes. Preserve the original checks. If an encoding narrows the claim, repair the encoding. Show the exact Lean type and definitions in review. Shared lemmas may support several targets. One rule alone cannot close a multi-rule ID.

For each admissible input prove the specified outcome or rejection. Prove soundness of acceptance and all required completeness, including rejection of invalid evidence. Specify validity independently of the checker. Prove joint satisfiability for each required reachable case, with concrete witnesses for successes, boundaries and reachable failures. Show coverage of the entire domain. Put malformed inputs in the domain of the rejection proof. A precondition cannot exclude a required case or assume the conclusion.

For external behavior, prove what follows from independently established facts. For empirical rules, formalize the complete decision on raw observations. Prove acceptance **if and only if** the independent protocol is satisfied, including the full inventory, admissible exclusions, order, attribution, calculations, thresholds and rejection of missing or conflicting records. For timing, include the frozen comparators, session pairing, individual samples, tail, completed work, multiplicity correction and budgets as applicable. Recompute from the authenticated observations and require the actual result specified by each rule. Proving the scoring algorithm cannot establish that an experiment happened or that a candidate won.

#### Assumptions and actual execution

Core applies to all targets. The other entries flag the external facts to examine for that ID.

| Category | Evidence to establish independently |
|---|---|
| Core | Pin Lean 4.37.0, imports, definitions, theorem type and executable identity. Check transitive axioms. Only `propext`, `Classical.choice` and `Quot.sound` are permitted. Reject `sorry`, admitted proofs, opaque substitutes for the claim and any other axiom. |
| Source | Bind original bytes, source identities, authorized selection and record completeness to independently checked digests and inventories. |
| Runtime | Identify the exact callable, parser, library, guards and dispatch events with independent observation of the running environment. |
| Execution | Account for process boundaries, event coverage, persistence and ordering from independent records. |
| Device | Establish hardware, loaded binary, actual launches, configuration, synchronization and trace coverage separately from arithmetic. |
| Timing | Bind raw samples to calibrated clocks, workloads, budgets and an independent schedule including failed runs and holdout identity. |

Categories confer no trust. Enumerate every premise actually used, including any outside the listed categories. For each unproved trusted premise, retain an independent justification, scope, validation and explicit owner approval tied to the revision. Never assume that the implementation, observer, data, checker or result is correct. Reject a circular premise or a missing approval.

Run the certified procedure directly where possible. Otherwise prove the required correspondence from the real inputs through decoding, computation and encoding to the consumed outputs. Bind each observation to the actual executable and compare the production decision to the formal decision, including negative cases. Label empirical checks separately. A sample cannot establish universal correspondence. For explicitly finite implementation checks such as device traces, retain the exact boundary tested and do not imply a proof of the binary.

#### Replay and retained results

W3 keeps proofs and private fixtures in BAMI. Provide the private Lake project under `lean/` using the pinned toolchain, with each target in `lean/Bami/Certification/<Module>.lean`. Import only pinned public definitions where needed. VIPER must never import BAMI. From BAMI's Lean directory run `lake build Bami.Certification.<Module>`, `lake env leanchecker -v Bami.Certification.<Module>` and `lake -q lean VerifyAxioms.lean`. W3 supplies this audit, checking the exact targets and types in all applicable modules. Fail on missing declarations, skipped modules or incomplete checks. Keep the reference independent of VIPER's implementation.

Substitute the module between `Certification` and the theorem name. Run `lean --version` in the project environment. Run `python -m pytest <path>::<symbol>` from the corresponding repository for **every** success and rejection case listed under each verifier, together with the existing integration, device, dataset and benchmark checks as applicable. Repeat at the exact candidate revision. Independently check the correspondence and try a weaker premise, bad evidence or a mismatched output.

Use section 5's evidence paths. Within the existing receipt for each rule, bind the requirement and verifier IDs to the reviewed proposition, theorem and proof dependencies, commands, toolchain, trusted premises and approvals, witnesses, axiom audit, production mapping, raw observations, case results and retained output digests. Record failed and skipped checks. Recheck affected proofs, premises, correspondence, tests and downstream evidence on change. Missing, failed or stale evidence leaves the ID open or blocked. Preserve earlier decisions with their original revision.

## 7. Propagation

The controller must verify each external VIPER receipt listed in the [checklist](../checklists/portable-acceptance.md) against both repositories' pinned candidates before closing the dependent block. The explicit requirements in the verifier conditions prevent a local passing test from waiving a cross-repository dependency. A changed dependency reopens the affected evidence. Preserve both original application steps until the linked checks pass.

## 8. Acceptance case

### A mean that changes roles

For programs 13 and 15, program 13 at restart 5 uses flat rows 133 and 146. It appears on the right in the first dot product of restarts 2 and 5, and on the left for restarts 5 and 6. Their four group sizes differ. Even when the two calls require different batches, there is one shared mean per worker. Verify the two roles and both source rows independently.

| Logical work per authorized worker | Means | Dot products |
|---|---:|---:|
| Expand the seven original fields | 47,472 | 23,736 |
| Share within each comparison | 7,912 | 7,912 |
| Share only within each of 57 group-size patterns | 1,781 | 6,456 |
| Share across all selected comparisons | 145 | 4,639 |

Measure these counts before algebraic rewrites on the frozen seven-field workload. Expanding the graph must recover 13,846 ordered fields and 65,850 row occurrences. Of the 145 means, 103 are singletons and 42 average multiple rows. Physical executions may differ after rewrites, eviction or retry. Record them separately.

### A rounding error that survives plausible checks

For programs 13 and 15, restarts 5 and 7, rounding the exact separation once gives `0x3fb705674be9f9ff`. Subtracting the two already rounded scores gives the adjacent value `0x3fb705674be9fa00`. Reject the latter for this input. The exploratory replay found 1,616 differences from this specific shortcut. Comparing against the historical CSV is a separate experiment.

These figures come from the earlier exploratory analysis. Reproduce them from the pinned inputs. Report disagreements with the smallest affected row and both derivations.

### Which cosine numbers must improve?

The saved fit has 19 vectors of 2,000 coordinates. Score all 171 unordered pairs. These historical medians came from separate experiments. Recreate the baselines side by side on the same hosts before making a speed claim.

| Experiment | Prior observation | Required comparison |
|---|---|---|
| [Warm arithmetic](https://github.com/pvd232/bami/blob/bd6e1f64f0c9343ecdc7c6145f680098ae82b743/evidence/entity-resolution/reuse/packed/README.md) | Direct NumPy 1.966 ms, prepared NumPy 0.338 ms, prepared application metric 0.417 ms | Include reused float64 rows and norms, the scalar order, prepared metric and vectorized dense NumPy. Account for preparation separately. |
| [Verified request](https://github.com/pvd232/bami/blob/bd6e1f64f0c9343ecdc7c6145f680098ae82b743/evidence/entity-resolution/reuse/frontier/README.md) | Warm Linux 11.083 ms, M1 4.654 ms. Respective p95 values 15.134 and 5.338 ms. | Replay VIPER a713d15aa728b07bb90bee6e57d778d6c8acb34c with its pinned checker and the strongest compatible subsequent build. |
| [First request](https://github.com/pvd232/bami/blob/bd6e1f64f0c9343ecdc7c6145f680098ae82b743/evidence/entity-resolution/reuse/frontier/first-request.md) | A different Linux experiment reduced first use from 585.93 to 526.98 ms. The isolated numerical probe reached 61.12 ms. | Repeat with the same Python revision and checker 45e3552c67d1d72eafa7d272491558e27d7db32a. Time the checker independently too. |

Match the archived service timer from the frozen plan through two independent executions, publication, verified reload and in-memory SVG. Preserve its exclusions for plan and owner creation, SVG file writing, shutdown and external driver assertions. Add separate complete-study timing. Reproduce 32-request sessions with the first request separate and warm requests 2–32. Include groups of 1, 2, 4, 8, 16 and 32 owners, total group latency and per-owner time. Report the original four-session descriptive summary, then apply the larger prespecified paired design for acceptance. Never reuse a prior owner's answer in the new implementation.

For the restart workload preserve 7,912 call-level group bindings and 47,472 expanded mean occurrences over the seven fields, 145 distinct groups, 103 singletons and 42 actual multirow means. Measure the score and full report separately. The former permits one dot per comparison and the latter requires four shared dots before further proved sharing. Verify the counts per checking scope. Compare 1,978 exact decisions and 13,846 ordered fields with the independent oracle. Rerun the complete timing suite on reserved inputs after tuning. Keep evidence under `evidence/portable-acceptance/<step>/<run-id>/` and large artifacts in versioned VIPER storage.


## 9. Implementation order

Start the independent enumeration while W1 and W2 develop the generic compiler and device paths. Verify the integrated table on both hosts before final device acceptance and report replay. Report work and GPU acceptance have separate evidence requirements. Both must pass before the combined overnight package can close.

## 10. Master checklist

Use the [private workspace](../checklists/portable-acceptance.toml) alongside the pinned VIPER workspace. All eight private blocks belong to W3. The controller owns integration and review.

## 11. Contract-owned PairBlocks

The controller marks its first block as drafting. Every future test link is a planned target. No implementation or scientific acceptance is recorded here.

<!-- contract-protocol:generated:start -->
**In progress.** [Jump to current PairBlock](#w3-pb-02)

**Checklist:** [BAMI scientific acceptance verification](../checklists/portable-acceptance.md)

### PairBlocks

<a id="w3-pb-01"></a>

#### <nobr><code>W3-PB-01</code></nobr>

**Status:** complete

**Requirement contribution:** W3 establishes the application input fixture and cross-checks its authenticated projection.

**Review handoff**

**What changed**

- BAMI-PM-05 candidate tree 16d5fed0b4f6decf9fd2da62620ccfb37d5335bf.
- Recover the pinned restart panel and compare every ordered source row.
- Check the independent enumeration against Lean and the VIPER projection.
- Repeat the private bridge after the v1 positional-axis and projected-role repair at tree 3ca210c2c0732c1f60ed82558931b0a1750d9c1f.
- Check declared theorem types before implicit insertion. Preserve binder modes recursively and audit every named target exactly once.

**Plan deviations:** The local projection comparison is provisional until the external PROJ-01 receipt and source approval are available.

**Start review:** [Open tested GitHub comparison](https://github.com/pvd232/bami/compare/ad46ba5c1d91aa5bb7ed53f2ceb1b1a39af73ee9...31b1176b81ffb12b04a05d439117fc4515178e65)

**Review these files**

- [Complete diff](../plans/portable-acceptance/W3-PB-01/patches/change.patch)
- [Inspect VerifyAxioms.lean](../lean/VerifyAxioms.lean)
- [Inspect Replay.lean](../lean/Replay.lean)
- [Inspect Selection.lean](../lean/Bami/Certification/Selection.lean)
- [Inspect verify_portable_acceptance.py](../scripts/verify_portable_acceptance.py)
- [Inspect portable_selection.py](../src/bami/diagnostics/portable_selection.py)
- [Inspect portable_projection.py](../src/bami/diagnostics/portable_projection.py)
- [Inspect test_portable_selection.py](../tests/programs/test_portable_selection.py)

**Evidence:** [Passing gate receipt](../receipts/portable-acceptance/W3-PB-01/20261216T134356Z.json)

**Decision:** <nobr><code>W3-PB-01</code></nobr> is complete; no further decision is required.

<details>
<summary>Implementation details</summary>

**Plan:** [plan.toml](../plans/portable-acceptance/W3-PB-01/plan.toml)

**Retained patch:** [patches/change.patch](../plans/portable-acceptance/W3-PB-01/patches/change.patch)

**Implementation roots:** [src](../src) · [lean](../lean) · [pyproject.toml](../pyproject.toml) · [uv.lock](../uv.lock) · [README.md](../README.md) · [scripts](../scripts)

**Test roots:** [tests](../tests)

**Dependencies:** None

**Gate steps:**

```bash
# build
(cd lean && lean --version)
# build
(cd lean && lake build Bami.Certification.Selection)
# build
(cd lean && lake env leanchecker -v Bami.Certification.Selection)
# build
(cd lean && lake -q lean VerifyAxioms.lean)
# typecheck
(cd . && pyrefly check --python-interpreter-path /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/bami-w3/.venv/bin/python scripts/verify_portable_acceptance.py src/bami/diagnostics/portable_selection.py src/bami/diagnostics/portable_projection.py tests/programs/test_portable_selection.py)
# test
(cd . && env PYTHONPATH=src:/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/src BAMI_PORTABLE_INPUTS=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/inputs VIPER_CHECKER=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/lean/.lake/build/bin/verifyPortableOutput VIPER_CHECKER_SHA256=71e9c7073fc5fc1ed190fd1c18510672e7257a7da11f9e67e5e337f5f0b99d2d /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/bami-w3/.venv/bin/python -m pytest -q -p no:cacheprovider tests/programs/test_portable_selection.py::test_recover_all_groups tests/programs/test_portable_selection.py::test_wrong_assignment tests/programs/test_portable_selection.py::test_missing_member tests/programs/test_portable_selection.py::test_duplicate_member tests/programs/test_portable_selection.py::test_reordered_gene tests/programs/test_portable_selection.py::test_renormalized_mean)
# test
(cd . && env PYTHONPATH=src:/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/src BAMI_PORTABLE_INPUTS=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/inputs VIPER_CHECKER=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/lean/.lake/build/bin/verifyPortableOutput VIPER_CHECKER_SHA256=71e9c7073fc5fc1ed190fd1c18510672e7257a7da11f9e67e5e337f5f0b99d2d /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/bami-w3/.venv/bin/python -m pytest -q -p no:cacheprovider tests/programs/test_portable_selection.py)
# test
(cd . && env PYTHONPATH=src:/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/src BAMI_PORTABLE_INPUTS=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/inputs VIPER_CHECKER=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/lean/.lake/build/bin/verifyPortableOutput VIPER_CHECKER_SHA256=71e9c7073fc5fc1ed190fd1c18510672e7257a7da11f9e67e5e337f5f0b99d2d /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/bami-w3/.venv/bin/python scripts/verify_portable_acceptance.py /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/inputs --checker /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/lean/.lake/build/bin/verifyPortableOutput --sha256 71e9c7073fc5fc1ed190fd1c18510672e7257a7da11f9e67e5e337f5f0b99d2d)
# documentation
(cd . && ruff check --select D --ignore D203,D213,D105,D107 scripts/verify_portable_acceptance.py src/bami/diagnostics/portable_selection.py src/bami/diagnostics/portable_projection.py tests/programs/test_portable_selection.py)
# lint
(cd . && ruff check scripts/verify_portable_acceptance.py src/bami/diagnostics/portable_selection.py src/bami/diagnostics/portable_projection.py tests/programs/test_portable_selection.py)
# lint
(cd . && ruff format --check scripts/verify_portable_acceptance.py src/bami/diagnostics/portable_selection.py src/bami/diagnostics/portable_projection.py tests/programs/test_portable_selection.py)
```

</details>

<a id="w3-pb-02"></a>

#### <nobr><code>W3-PB-02</code></nobr>

**Status:** review

**Requirement contribution:** W3 constructs the independent reference and rounding counterexample.

**Review handoff**

**What changed**

- BAMI-REF-01 candidate tree fe1d8f1439c4b41fbe8d54a1b8246ced23466065.
- Independently enumerate reference results and check ordered fields, exact rounding and the sentinel on the saved inputs.

**Plan deviations:** Private host results remain provisional pending the external input, proof and runtime receipts.

**Start review:** [Open tested GitHub comparison](https://github.com/pvd232/bami/compare/b8a2bbd8f736d8a574ab53a81e89aa79fc44fc21...0b9410fe049138eafd29c1b18517b441aed9fcbf)

**Review these files**

- [Complete diff](../plans/portable-acceptance/W3-PB-02/patches/change.patch)
- [Inspect Reference.lean](../plans/portable-acceptance/W3-PB-02/patches/change.patch#L1)
- [Inspect Reference.md](../plans/portable-acceptance/W3-PB-02/patches/change.patch#L205)
- [Inspect ReplayReference.lean](../plans/portable-acceptance/W3-PB-02/patches/change.patch#L299)
- [Inspect VerifyAxioms.lean](../plans/portable-acceptance/W3-PB-02/patches/change.patch#L334)
- [Inspect lakefile.toml](../plans/portable-acceptance/W3-PB-02/patches/change.patch#L400)
- [Inspect portable_reference.py](../plans/portable-acceptance/W3-PB-02/patches/change.patch#L412)
- [Inspect reference_replay.py](../plans/portable-acceptance/W3-PB-02/patches/change.patch#L692)
- [Inspect test_portable_reference.py](../plans/portable-acceptance/W3-PB-02/patches/change.patch#L786)

**Evidence:** [Passing gate receipt](../receipts/portable-acceptance/W3-PB-02/20261216T165108Z.json)

**Decision:** Approve <nobr><code>W3-PB-02</code></nobr>, or return it with findings.

<details>
<summary>Implementation details</summary>

**Plan:** [plan.toml](../plans/portable-acceptance/W3-PB-02/plan.toml)

**Retained patch:** [patches/change.patch](../plans/portable-acceptance/W3-PB-02/patches/change.patch)

**Implementation roots:** [src](../src) · [lean](../lean) · [pyproject.toml](../pyproject.toml) · [uv.lock](../uv.lock) · [README.md](../README.md) · [scripts](../scripts)

**Test roots:** [tests](../tests)

**Dependencies:** <nobr><code>W3-PB-01</code></nobr>

**Gate steps:**

```bash
# build
(cd lean && lean --version)
# build
(cd lean && lake build Bami.Certification.Selection Bami.Certification.Reference)
# build
(cd lean && lake env leanchecker -v Bami.Certification.Selection Bami.Certification.Reference)
# build
(cd lean && lake -q lean VerifyAxioms.lean)
# typecheck
(cd . && pyrefly check --python-interpreter-path /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/bami-w3/.venv/bin/python src/bami/diagnostics/portable_reference.py src/bami/diagnostics/reference_replay.py tests/programs/test_portable_reference.py)
# test
(cd . && env PYTHONPATH=src:/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/src BAMI_PORTABLE_INPUTS=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/inputs VIPER_CHECKER=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/lean/.lake/build/bin/verifyPortableOutput VIPER_CHECKER_SHA256=71e9c7073fc5fc1ed190fd1c18510672e7257a7da11f9e67e5e337f5f0b99d2d /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/bami-w3/.venv/bin/python -m pytest -q -p no:cacheprovider tests/programs/test_portable_reference.py::test_exact_keyed_reference tests/programs/test_portable_reference.py::test_premature_rounding tests/programs/test_portable_reference.py::test_mistaken_winner tests/programs/test_portable_reference.py::test_reused_evaluator)
# test
(cd . && env PYTHONPATH=src:/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/src BAMI_PORTABLE_INPUTS=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/inputs VIPER_CHECKER=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/lean/.lake/build/bin/verifyPortableOutput VIPER_CHECKER_SHA256=71e9c7073fc5fc1ed190fd1c18510672e7257a7da11f9e67e5e337f5f0b99d2d /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/bami-w3/.venv/bin/python -m pytest -q -p no:cacheprovider tests/programs/test_portable_reference.py tests/programs/test_portable_selection.py)
# test
(cd . && env PYTHONPATH=src:/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/src BAMI_PORTABLE_INPUTS=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/inputs VIPER_CHECKER=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/lean/.lake/build/bin/verifyPortableOutput VIPER_CHECKER_SHA256=71e9c7073fc5fc1ed190fd1c18510672e7257a7da11f9e67e5e337f5f0b99d2d /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/bami-w3/.venv/bin/python scripts/verify_portable_acceptance.py /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/inputs --checker /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/lean/.lake/build/bin/verifyPortableOutput --sha256 71e9c7073fc5fc1ed190fd1c18510672e7257a7da11f9e67e5e337f5f0b99d2d)
# documentation
(cd . && ruff check --select D --ignore D203,D213,D105,D107 src/bami/diagnostics/portable_reference.py src/bami/diagnostics/reference_replay.py tests/programs/test_portable_reference.py)
# lint
(cd . && ruff check src/bami/diagnostics/portable_reference.py src/bami/diagnostics/reference_replay.py tests/programs/test_portable_reference.py)
# lint
(cd . && ruff format --check src/bami/diagnostics/portable_reference.py src/bami/diagnostics/reference_replay.py tests/programs/test_portable_reference.py)
```

</details>

<a id="w3-pb-03"></a>

#### <nobr><code>W3-PB-03</code></nobr>

**Status:** drafting

**Requirement contribution:** W3 checks graph counts and every original use against the independent enumeration.

**Review handoff**

**What changed**

- BAMI-CSE-01 candidate tree 886f3adabfa5cc95a2c541cd4b4c7e7f3e9ebbd4.
- Verify per-worker path expansion, mathematical outputs and four sharing controls.
- Enforce independent trace ownership and check the resident nonsingleton events.

**Plan deviations:** Local, provisional verifier only. CSE-01 through CSE-05 and GPU-02, the accepted production policy, and independent process observations remain open.

**Start work:** [Open current plan](../plans/portable-acceptance/W3-PB-03/plan.toml)

**Review these files**

- [Complete diff](../plans/portable-acceptance/W3-PB-03/patches/change.patch)
- [Inspect Selection.lean](../plans/portable-acceptance/W3-PB-03/patches/change.patch#L1)
- [Inspect ReplayCounts.lean](../plans/portable-acceptance/W3-PB-03/patches/change.patch#L455)
- [Inspect VerifyAxioms.lean](../plans/portable-acceptance/W3-PB-03/patches/change.patch#L507)
- [Inspect portable_reuse.py](../plans/portable-acceptance/W3-PB-03/patches/change.patch#L796)
- [Inspect test_portable_reuse.py](../plans/portable-acceptance/W3-PB-03/patches/change.patch#L1182)

**Evidence:** No passing gate receipt.

**Decision:** Run the current PairBlock plan.

<details>
<summary>Implementation details</summary>

**Plan:** [plan.toml](../plans/portable-acceptance/W3-PB-03/plan.toml)

**Retained patch:** [patches/change.patch](../plans/portable-acceptance/W3-PB-03/patches/change.patch)

**Implementation roots:** [src](../src) · [lean](../lean) · [pyproject.toml](../pyproject.toml) · [uv.lock](../uv.lock) · [README.md](../README.md) · [scripts](../scripts)

**Test roots:** [tests](../tests)

**Dependencies:** <nobr><code>W3-PB-01</code></nobr>

**Gate steps:**

```bash
# build
(cd lean && lean --version)
# build
(cd lean && lake build Bami.Certification.Selection)
# build
(cd lean && lake env leanchecker -v Bami.Certification.Selection)
# build
(cd lean && lake -q lean VerifyAxioms.lean)
# typecheck
(cd . && pyrefly check --python-interpreter-path /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/bami-w3/.venv/bin/python src/bami/diagnostics/portable_reuse.py tests/programs/test_portable_reuse.py)
# test
(cd . && env PYTHONPATH=src:/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/src BAMI_PORTABLE_INPUTS=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/inputs VIPER_CHECKER=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/lean/.lake/build/bin/verifyPortableOutput VIPER_CHECKER_SHA256=71e9c7073fc5fc1ed190fd1c18510672e7257a7da11f9e67e5e337f5f0b99d2d /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/bami-w3/.venv/bin/python -m pytest -q -p no:cacheprovider tests/programs/test_portable_reuse.py::test_match_graph_and_uses tests/programs/test_portable_reuse.py::test_dropped_consumer tests/programs/test_portable_reuse.py::test_reused_worker tests/programs/test_portable_reuse.py::test_cross_role_substitution tests/programs/test_portable_reuse.py::test_false_savings tests/programs/test_portable_reuse.py::test_bindings_as_expanded_uses)
# test
(cd . && env PYTHONPATH=src:/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/src BAMI_PORTABLE_INPUTS=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/inputs VIPER_CHECKER=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/lean/.lake/build/bin/verifyPortableOutput VIPER_CHECKER_SHA256=71e9c7073fc5fc1ed190fd1c18510672e7257a7da11f9e67e5e337f5f0b99d2d /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/bami-w3/.venv/bin/python -m pytest -q -p no:cacheprovider tests/programs/test_portable_reuse.py tests/programs/test_portable_selection.py)
# test
(cd . && env PYTHONPATH=src:/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/src BAMI_PORTABLE_INPUTS=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/inputs VIPER_CHECKER=/Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/lean/.lake/build/bin/verifyPortableOutput VIPER_CHECKER_SHA256=71e9c7073fc5fc1ed190fd1c18510672e7257a7da11f9e67e5e337f5f0b99d2d /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/bami-w3/.venv/bin/python scripts/verify_portable_acceptance.py /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/inputs --checker /Users/machina/Documents/ChatGPT/Bami/overnight-4425aefe7f88/viper-w1/lean/.lake/build/bin/verifyPortableOutput --sha256 71e9c7073fc5fc1ed190fd1c18510672e7257a7da11f9e67e5e337f5f0b99d2d)
# documentation
(cd . && ruff check --select D --ignore D203,D213,D105,D107 src/bami/diagnostics/portable_reuse.py tests/programs/test_portable_reuse.py)
# lint
(cd . && ruff check src/bami/diagnostics/portable_reuse.py tests/programs/test_portable_reuse.py)
# lint
(cd . && ruff format --check src/bami/diagnostics/portable_reuse.py tests/programs/test_portable_reuse.py)
```

</details>

<a id="w3-pb-04"></a>

#### <nobr><code>W3-PB-04</code></nobr>

**Status:** waiting

**Requirement contribution:** W3 verifies the complete restart report on both CPU hosts.

**Plan:** None

**Current receipt:** None

**Dependencies:** <nobr><code>W3-PB-02</code></nobr>, <nobr><code>W3-PB-03</code></nobr>

**Next action:** Wait for the declared dependencies.

<a id="w3-pb-05"></a>

#### <nobr><code>W3-PB-05</code></nobr>

**Status:** waiting

**Requirement contribution:** W3 verifies the actual device execution using W2 evidence.

**Plan:** None

**Current receipt:** None

**Dependencies:** <nobr><code>W3-PB-04</code></nobr>

**Next action:** Wait for the declared dependencies.

<a id="w3-pb-06"></a>

#### <nobr><code>W3-PB-06</code></nobr>

**Status:** waiting

**Requirement contribution:** W3 rebuilds and validates the diagnostic report with links to its original evidence.

**Plan:** None

**Current receipt:** None

**Dependencies:** <nobr><code>W3-PB-04</code></nobr>

**Next action:** Wait for the declared dependencies.

<a id="w3-pb-07"></a>

#### <nobr><code>W3-PB-07</code></nobr>

**Status:** waiting

**Requirement contribution:** W3 freezes the historical and native service comparisons and reserved application inputs.

**Plan:** None

**Current receipt:** None

**Dependencies:** <nobr><code>W3-PB-05</code></nobr>, <nobr><code>W3-PB-06</code></nobr>

**Next action:** Wait for the declared dependencies.

<a id="w3-pb-08"></a>

#### <nobr><code>W3-PB-08</code></nobr>

**Status:** waiting

**Requirement contribution:** W3 replays private workloads, publishes results within the private evidence store and independently audits the final verdicts.

**Plan:** None

**Current receipt:** None

**Dependencies:** <nobr><code>W3-PB-07</code></nobr>

**Next action:** Wait for the declared dependencies.


### Requirements

| Requirement | Claim | Progress | Verifiers | PairBlocks |
|---|---|---|---|---|
| <nobr><code>BAMI-CSE-01</code></nobr> | Authorize one finite workload for the frozen panel. Reproduce the operation counts, original uses and role changes independently for each process before algebraic rewrites. | in_progress | <nobr><code>VR-COUNTS</code></nobr> | <nobr><code>W3-PB-03</code></nobr> |
| <nobr><code>BAMI-GPU-01</code></nobr> | Verify real dense execution on the original 19 vectors and actual GPU execution on all eligible restart comparisons. Require the same fields and signs as the accepted CPU reference. | planned | <nobr><code>VR-PANEL</code></nobr> | <nobr><code>W3-PB-05</code></nobr> |
| <nobr><code>BAMI-PERF-01</code></nobr> | Reproduce the saved cosine baseline and freeze the private holdout and complete timing manifest before any optimization round. | planned | <nobr><code>VR-ANCHORS</code></nobr> | <nobr><code>W3-PB-07</code></nobr> |
| <nobr><code>BAMI-PERF-02</code></nobr> | Reproduce the full panel, optimized comparison and independent study after four controlled rounds. Keep timing and accuracy verdicts separate. | planned | <nobr><code>VR-HOLDOUT</code></nobr> | <nobr><code>W3-PB-08</code></nobr> |
| <nobr><code>BAMI-PM-05</code></nobr> | Recover the four exact candidate lists for every eligible restart comparison from the pinned fit and assignment matrix. Authenticate identities, multiplicities and column order before extracting a typed value. | complete | <nobr><code>VR-GROUPS</code></nobr> | <nobr><code>W3-PB-01</code></nobr> |
| <nobr><code>BAMI-PM-09</code></nobr> | Reconstruct and independently check 1978 unique comparisons, 13846 ordered fields and every exact classification with original identities, on Linux and macOS. | planned | <nobr><code>VR-TABLE</code></nobr> | <nobr><code>W3-PB-04</code></nobr> |
| <nobr><code>BAMI-REF-01</code></nobr> | Derive each of the seven fields exactly from the original input bits independently of the production expression translator, optimizer, evaluators and numerical encoder. | in_progress | <nobr><code>VR-ORACLE</code></nobr> | <nobr><code>W3-PB-02</code></nobr> |
| <nobr><code>REPORT-01</code></nobr> | Derive tables, distributions and charts from independently reloaded measurements. Link every displayed value to its contributing records, checked aggregation and verification status. | planned | <nobr><code>VR-REPORT</code></nobr> | <nobr><code>W3-PB-06</code></nobr> |

### Verification rules

| Rule | Requirements | Acceptance conditions | Success case | Rejection cases |
|---|---|---|---|---|
| <nobr><code>VR-ANCHORS</code></nobr> | <nobr><code>BAMI-PERF-01</code></nobr> | Require the stable VIPER PERF-01 candidate. On both CPU hosts pin the archived input, past Python and Lean revisions and every native variant. Retain all 171 words per variant. Distinguish numerical loops, cold execution, warm single-owner and grouped sessions, verified reload, chart rendering and whole studies. Run paired contemporary controls. Static historical times never decide a win.<br>Include the actual 19 by 2000 input and the 1978 restart comparisons with multiplicities and decisions. Register disjoint supplemental data for final evaluation. Lock placements, resources, sample budgets, seed, baseline source hashes, machine identities and invalid-case handling.<br>Lean 4.37.0 · BAMI-PERF-01 · Bami.Certification.Benchmark.anchors_complete · VR-ANCHORS. Prove the complete claim under section 6. The private lock covers the original panel, every agreed historical and native comparator and a disjoint holdout before any round. Each control reproduces its own designated arithmetic and service boundary. Premises include Source Timing Execution. Production check — Check pinned code, hosts, data, samples, setup exclusions and time order against independently recreated comparisons and the public baseline receipt. Require replay, audit and retained evidence under section 6 (SHA-256 6158632e918e0d2d11d8d3de84f877ee279868b8bd22a8beae0feb0826ac48c2). | [test_pin_both_hosts_and_all_timings](../tests/programs/test_portable_historical_baseline.py) | [test_mixed_historical_samples](../tests/programs/test_portable_historical_baseline.py)<br>[test_missing_prepared_norms](../tests/programs/test_portable_historical_baseline.py)<br>[test_rendering_omitted](../tests/programs/test_portable_historical_baseline.py)<br>[test_skipped_replay](../tests/programs/test_portable_historical_baseline.py) |
| <nobr><code>VR-COUNTS</code></nobr> | <nobr><code>BAMI-CSE-01</code></nobr> | Check the four count rows and source occurrences in section 8, including the same verified mean used at two different positions and in two batches. Expand every root. Exercise sharing disabled, per-call, within 57 group patterns and workload-wide, with fixed mathematical outputs.<br>Observe exactly one physical evaluation per resident shared nonsingleton mean per worker under the control policy. Track real retries and spills separately. Require accepted CSE-01 through CSE-05 and GPU-02 on the pinned candidate. Reject a trace reused by another process or a performance claim based only on graph counts.<br>For the seven-field request, distinguish four call-level group bindings from 24 expanded mean occurrences per comparison. Recover 7912 bindings and 47472 mean occurrences from the original seven-field requests before rewrites, including repeated paths.<br>Lean 4.37.0 · BAMI-CSE-01 · Bami.Certification.Selection.panel_counts · VR-COUNTS. Prove the complete claim under section 6. For the frozen workload, expanding each of the four sharing controls recovers exactly the original ordered paths and the specified counts. Prove the distinction between 7912 bindings and 47472 expanded mean occurrences across all seven fields. Premises include Source Execution. Production check — Check both workers against independent counts by group, role, row and pre-rewrite path. Separate logical counts from eviction and retries. Require replay, audit and retained evidence under section 6 (SHA-256 6158632e918e0d2d11d8d3de84f877ee279868b8bd22a8beae0feb0826ac48c2). | [test_match_graph_and_uses](../tests/programs/test_portable_reuse.py) | [test_dropped_consumer](../tests/programs/test_portable_reuse.py)<br>[test_reused_worker](../tests/programs/test_portable_reuse.py)<br>[test_cross_role_substitution](../tests/programs/test_portable_reuse.py)<br>[test_false_savings](../tests/programs/test_portable_reuse.py)<br>[test_bindings_as_expanded_uses](../tests/programs/test_portable_reuse.py) |
| <nobr><code>VR-GROUPS</code></nobr> | <nobr><code>BAMI-PM-05</code></nobr> | Bind the three SHA-256 digests, run, output, inventory and interpretation in the pinned scientific contract. Freeze the 51 program pairs. Enumerate eligible restarts and ordered keys independently. Compare the selected indices to all matching rows in the original assignment matrix. Keep original gene order, distinct equal rows, source location and mean magnitude.<br>Separate absent programs from missing members. Verify the 2, 2, 1, 1 case at (13, 15, 5, 6). Reject swapped equal-valued identities, a changed count, order, assignment or digest and premature renormalization. Require an accepted VIPER PROJ-01 receipt on the integrated candidate.<br>Lean 4.37.0 · BAMI-PM-05 · Bami.Certification.Selection.groups_complete · VR-GROUPS. Prove the complete claim under section 6. For each eligible key from the original fit, selection returns precisely the four ordered candidate groups with every original occurrence, multiplicity and label. Missing or substituted members reject. Absence has its specified meaning. Premises include Source. Production check — Re-enumerate all keys and original rows from pinned assignments independently. Verify all three source digests and the required projection receipt. Require replay, audit and retained evidence under section 6 (SHA-256 6158632e918e0d2d11d8d3de84f877ee279868b8bd22a8beae0feb0826ac48c2). | [test_recover_all_groups](../tests/programs/test_portable_selection.py) | [test_wrong_assignment](../tests/programs/test_portable_selection.py)<br>[test_missing_member](../tests/programs/test_portable_selection.py)<br>[test_duplicate_member](../tests/programs/test_portable_selection.py)<br>[test_reordered_gene](../tests/programs/test_portable_selection.py)<br>[test_renormalized_mean](../tests/programs/test_portable_selection.py) |
| <nobr><code>VR-HOLDOUT</code></nobr> | <nobr><code>BAMI-PERF-02</code></nobr> | Record four round receipts and run fresh measurements on the same saved panel and reserved inputs. Submit all rows including missed goals before the generic verdict. Recompute the PERF-02 and PERF-03 decisions independently from raw sessions afterward. Require both receipts, including all applicable framework and device comparisons.<br>Recheck both independent workers, provenance, 361 Gram entries, 171 cosines, 1978 comparisons, 13846 fields, exact signs and fresh chart regeneration. Include all costs. No numeric-only shortcut or resource-budget excess can close the full service claim.<br>Lean 4.37.0 · BAMI-PERF-02 · Bami.Certification.Benchmark.holdout_decision_iff · VR-HOLDOUT. Prove the complete claim under section 6. The final audit passes exactly when all four round receipts, every required study comparison and both generic verdicts hold on the reserved inputs with full scientific parity. Timing and accuracy verdicts remain separate. Premises include Timing Execution Device. Production check — Recompute every decision from the submitted raw sessions after generic verdicts and independently reconstruct fields, signs, Gram decisions and reports. Reject reused tuning data or an omitted comparator. Require replay, audit and retained evidence under section 6 (SHA-256 6158632e918e0d2d11d8d3de84f877ee279868b8bd22a8beae0feb0826ac48c2). | [test_audit_all_application_comparisons](../tests/programs/test_portable_benchmark_holdout.py) | [test_skipped_host](../tests/programs/test_portable_benchmark_holdout.py)<br>[test_unseen_regression](../tests/programs/test_portable_benchmark_holdout.py)<br>[test_omitted_p95](../tests/programs/test_portable_benchmark_holdout.py)<br>[test_cherry_picked_case](../tests/programs/test_portable_benchmark_holdout.py)<br>[test_substituted_fast_answer](../tests/programs/test_portable_benchmark_holdout.py) |
| <nobr><code>VR-ORACLE</code></nobr> | <nobr><code>BAMI-REF-01</code></nobr> | Use independent integer or rational arithmetic, count denominators, explicit ties-to-even conversion and exact signs. Validate rounding against independent boundary fixtures. Emit all seven exact values and binary64 encodings per key. Compare the shortcut that subtracts two separately rounded scores to the exact gap.<br>For (13, 15, 5, 7) require 0x3fb705674be9f9ff and reject 0x3fb705674be9fa00. Reconcile the baseline count of 1616 shortcut discrepancies. Resolve a mismatch against the pinned inputs before accepting the reference. Keep CSV comparison separate.<br>Lean 4.37.0 · BAMI-REF-01 · Bami.Certification.Reference.independent_reference · VR-ORACLE. Prove the complete claim under section 6. The separate reference procedure derives all seven exact fields, signs and correctly encoded outputs from the original bits and correct denominators. Independence excludes the production translator, optimizer, evaluator and encoder. Premises include Source Execution. Production check — Audit reference dependencies and execution separately, compare integer arithmetic to exact fixtures and reproduce the pinned rounding discrepancy and shortcut count. Require replay, audit and retained evidence under section 6 (SHA-256 6158632e918e0d2d11d8d3de84f877ee279868b8bd22a8beae0feb0826ac48c2). | [test_exact_keyed_reference](../tests/programs/test_portable_reference.py) | [test_premature_rounding](../tests/programs/test_portable_reference.py)<br>[test_mistaken_winner](../tests/programs/test_portable_reference.py)<br>[test_reused_evaluator](../tests/programs/test_portable_reference.py) |
| <nobr><code>VR-PANEL</code></nobr> | <nobr><code>BAMI-GPU-01</code></nobr> | Bind GPU-04 through GPU-06 and BE-01 evidence to this candidate. From ordinary requests observe a single 19 by 2000 times 2000 by 19 GPU matrix multiplication. Check all 361 proposed entries after certification or exact retry. Recover 171 distinct unordered off-diagonal pairs in the original order. Check normalized cosines separately with both exact squared norms and the zero-norm policy.<br>Force exact multiword, certified fast and automatic paths on the restart panel. Recheck all answers, observed launches, retry counts, accepted intervals and reload. Require actual fast acceptance and ambiguous retry on controlled fixtures. No CPU-only trace or unverifiable arithmetic can close either device claim. Retain transfer, memory, cold, warm and end-to-end timings.<br>Observe one logical cuBLAS GEMM per independent forced worker and separate raw proposals for all 361 entries per worker. Count internal launches separately. Require independent verification or logged exact correction for every entry and preserve the two process identities.<br>Lean 4.37.0 · BAMI-GPU-01 · Bami.Certification.Panel.panel_device_checked · VR-PANEL. Prove the complete claim under section 6. Every required GPU path reconstructs the accepted host decisions. One logical dense product per forced worker yields 361 independently adjudicated entries and the 171 requested norm-aware pairs in order. Missing real device work rejects. Premises include Device Source. Production check — Join the actual 19 by 2000 inputs, worker-local proposals, independent normalization and all restart paths, checking forced acceptances, retries and fresh results. Require replay, audit and retained evidence under section 6 (SHA-256 6158632e918e0d2d11d8d3de84f877ee279868b8bd22a8beae0feb0826ac48c2). | [test_real_gram_and_restart_gpu](../tests/programs/test_portable_panel.py) | [test_cpu_disguised_as_gpu](../tests/programs/test_portable_panel.py)<br>[test_dot_as_cosine](../tests/programs/test_portable_panel.py)<br>[test_missing_pair](../tests/programs/test_portable_panel.py)<br>[test_false_certificate](../tests/programs/test_portable_panel.py)<br>[test_panel_reused_between_workers](../tests/programs/test_portable_panel.py) |
| <nobr><code>VR-REPORT</code></nobr> | <nobr><code>REPORT-01</code></nobr> | Rebuild comparison rows, program-pair summaries, restart gap distributions, exact win and reversal counts, and the center-pair view from accepted records. Preserve field addresses, order, grouping and bin definitions, formulas, units and contributing IDs. Check numerical summaries and group membership against the independent reference. Bind the report schema and transformations to checked Lean semantics.<br>Reopen in a fresh process. Verify chart data and associated sources independent of display pixels. Fail on a substituted point, stale link, duplicated comparison, changed bin, changed aggregate or unjustified status. A separate mixed-report fixture must visibly retain each native label. Exclude native fields from certified scientific acceptance.<br>Preserve the requested ordered observation inventory independently of repeated diagnostic text. Reject dropped, duplicated or misaddressed fields, including two equal native values at different steps, in fresh readers and all contributing series. Reconcile report membership with the declared selection.<br>Lean 4.37.0 · REPORT-01 · Bami.Certification.Report.report_lineage · VR-REPORT. Prove the complete claim under section 6. Every accepted summary, distribution, chart datum and exported field is exactly its declared transformation of the selected reloaded observations with the right order, multiplicity, provenance and status. Altered lineage rejects. Premises include Source Execution. Production check — Rebuild every series, point, bin and aggregate independently from recorded addresses. Compare native duplicates at different steps and mixed guarantee labels. Require replay, audit and retained evidence under section 6 (SHA-256 6158632e918e0d2d11d8d3de84f877ee279868b8bd22a8beae0feb0826ac48c2). | [test_regenerate_from_verified_records](../tests/programs/test_portable_report.py) | [test_stale_point](../tests/programs/test_portable_report.py)<br>[test_wrong_bucket](../tests/programs/test_portable_report.py)<br>[test_substituted_field](../tests/programs/test_portable_report.py)<br>[test_native_upgrade](../tests/programs/test_portable_report.py)<br>[test_deduplicated_native_values](../tests/programs/test_portable_report.py) |
| <nobr><code>VR-TABLE</code></nobr> | <nobr><code>BAMI-PM-09</code></nobr> | Require the integrated PM-08, GPU-03, FE-05 and ROUTE-03 evidence. Check the scalar one-dot route and four-dot seven-field diagnostic against the original canonical expressions through both workers. Recheck the 171 baseline center cosines with the existing checker. Compare reference, unoptimized, optimized and freshly reloaded records on both hosts.<br>Require exact key coverage, four matching multiplicities per key, 1937 original wins, 41 reversals and zero ties by key. Fail on a changed bit, missing or repeated row, changed sign, changed field order or reason, a status downgrade or native substitution. Separately report count of changed words, maximum absolute difference and worst key per field against archived NumPy values.<br>Require the matching VIPER FE-06 translation receipt before certified host closure, including the report dependency. Earlier replay remains provisional. Independent canonical host verification may establish the reference before accelerated CERT-01, which remains mandatory for independent accelerated verification.<br>Require the matching CERT-01 independent-checker receipt on the integrated candidate for final BAMI-PM-09 and dependent REPORT-01 closure. Host and report checks may proceed provisionally before FE-06 or CERT-01. Neither a host oracle nor numerical parity may close those steps early.<br>Lean 4.37.0 · BAMI-PM-09 · Bami.Certification.Reference.panel_reconstructed · VR-TABLE. Prove the complete claim under section 6. The accepted host records are a bijection with the eligible keys and seven ordered fields per key. On each required host all 1978 comparisons, 13846 fields, exact classifications and reload identities agree with the independent oracle. Provisional work cannot close the claim. Premises include Source Execution. Production check — Verify the Linux and macOS inventories independently from the fit, including the 1937 wins and 41 reversals, missing or duplicated rows, changed signs and matching external receipts. Require replay, audit and retained evidence under section 6 (SHA-256 6158632e918e0d2d11d8d3de84f877ee279868b8bd22a8beae0feb0826ac48c2). | [test_verify_every_field_and_sign](../tests/programs/test_portable_comparison.py) | [test_duplicate_instead_of_missing](../tests/programs/test_portable_comparison.py)<br>[test_native_row](../tests/programs/test_portable_comparison.py)<br>[test_one_changed_bit](../tests/programs/test_portable_comparison.py)<br>[test_stale_selection](../tests/programs/test_portable_comparison.py)<br>[test_host_closure_without_translation](../tests/programs/test_portable_comparison.py)<br>[test_host_closure_without_checker](../tests/programs/test_portable_comparison.py) |
<!-- contract-protocol:generated:end -->

## 12. ContractTarget

| Target | Rule |
|---|---|
| Candidate lists and reference | VR-GROUPS and VR-ORACLE |
| Original and shared workload | VR-COUNTS |
| Full host comparison and dense device execution | VR-TABLE and VR-PANEL |
| Reconstructible report | VR-REPORT |
| Historical service, strongest native comparisons and final holdout | VR-ANCHORS and VR-HOLDOUT |

## Amendment A · Scientific questions

REPORT-01 retains ownership of the paper outputs. VR-QUESTIONS adds the pair and sensitivity selections to VR-REPORT. Use the independently reconstructed panel and the authorized run's comparison-to-result map. In panel order, collect each program pair's eligible comparisons. Separately, for each of the twelve restarts, exclude every comparison involving that restart and retain the reason. Both questions read the same exact gap field and preserve distinct measurement addresses.

Save each diagnostic independently. Rebuild the paper table and figure from those saved IDs. Compare their ordered memberships and exclusions to the authorized inventory in addition to the recursive VIPER audit. A missing or exchanged address invalidates the finding even when the two values are equal. The selection proof covers endpoint exclusion and order. The full numerical panel, report acceptance and cross-host certification remain open.
