# BAMI and VIPER · Verified Program Comparisons

## Terminal outcome

Open the frozen BAMI fit, select retained centers **13 and 15**, evaluate `cosine_similarity` and reload a diagnostic field linked to its exact measurement. The evidence must identify the original fit, lookup rule, ordered keys and both executions. Reversing the keys in both receipts must fail before any numerical comparison. The [contract](../contracts/entity-resolution.md) defines this guarantee.

## Integration status

**All seven blocks passed review and are merged.** [VIPER #54](https://github.com/pvd232/viper/pull/54) integrated `7d54609` into `preview/0.7.6b2` at [`b54a7e5`](https://github.com/pvd232/viper/commit/b54a7e54f6245d237185b02705329009f7d573bc). [BAMI #7](https://github.com/pvd232/bami/pull/7) integrated `ed1bc66` into `manual/normalize-atlas` at [`484c1a0`](https://github.com/pvd232/bami/commit/484c1a0f442d8b22f7d58e04deaa6d63c74e688d). Both merge trees match the reviewed revisions.

The earlier [BAMI #8](https://github.com/pvd232/bami/pull/8) integrated [a51f6b4](https://github.com/pvd232/bami/commit/a51f6b4b515120e99f3c52d92af90fcad6b96411) into `manual/normalize-atlas` at [d2641ae](https://github.com/pvd232/bami/commit/d2641ae8e8465c1a3cb61b873b367467b67db380). [Locked setup](https://github.com/pvd232/bami/blob/d2641ae8e8465c1a3cb61b873b367467b67db380/README.md#verified-center-comparison) uses VIPER 0.7.6b4 at `0fe4dd9` and a matching executable per platform. The library remains a preview. The Linux suite passed 69 tests and the M1 passed 53 program tests. The [saved matrix](https://github.com/pvd232/bami/blob/d2641ae8e8465c1a3cb61b873b367467b67db380/reports/verified-centers-2026-12-15/README.md) reproduces all 171 original observations under the pinned version.

**Execution plan.** Authenticate the original fit and freeze the metric and assignment. Initialize independent measurement and verification workers. Preserve each actual entry and verify every binding before comparing scores. Reload the original field by its occurrence. Test full lookup coverage separately.

## Portable diagnostic integration

[VIPER #62](https://github.com/pvd232/viper/pull/62) merged at [`c880179`](https://github.com/pvd232/viper/commit/c88017903fc15cf69b94abc3a85f37f2fc9a9a8b) and [#63](https://github.com/pvd232/viper/pull/63) at [`530f347`](https://github.com/pvd232/viper/commit/530f34701ec74f22410120ba92fb415d94f57782). Their merged tree equals the tested combined tree. [BAMI #10](https://github.com/pvd232/bami/pull/10) installed the [updated lock and checker pins](https://github.com/pvd232/bami/blob/ad46ba5c1d91aa5bb7ed53f2ceb1b1a39af73ee9/README.md#verified-center-comparison) on `manual/normalize-atlas` at `ad46ba5`. The package remains the 0.7.6b5 preview.

The pinned run passed 71 Linux tests and 55 macOS program tests. Independent interpreters reloaded the 13/15 pair and both full reports on each system, reproduced each SVG and checked field identities, ordered bindings, execution IDs and score words. The Intel Xeon Linux checker reproduced the prior AMD EPYC executable digest. The Mac M1 and Linux portable runs reproduced the [171-word reference](../evidence/entity-resolution/reuse/production/records.txt) and returned 0.8998083548180013 for 13/15. Local BLAS results differed on 138 pairs.

[VIPER #61](https://github.com/pvd232/viper/pull/61) merged at [a59d184](https://github.com/pvd232/viper/commit/a59d184e4e944527cb2ce2c219e21cb348f090f2). [BAMI #9](https://github.com/pvd232/bami/pull/9) merged at [193f356](https://github.com/pvd232/bami/commit/193f35654b2348b0c5d595ac412d0ca78e6c634b). The [measurement report](../evidence/entity-resolution/reuse/production/README.md) includes proof boundaries, stress cases, timing controls and reproduction commands.

- [x] Pin VIPER 0.7.6b5, the metric and both host checker builds. Rebuild from the locked archive. Replay 25 Lean modules per host and compare the generated schema.
- [x] Exercise both execution paths, independent reload, the complete plot and negative cases. [All 16 VIPER checks](https://github.com/pvd232/viper/actions/runs/49598228278) passed. BAMI passed 71 Linux tests and 55 Mac program tests.
- [x] Confirm all 171 portable scores match across hosts. Reproduce the subnormal failure with flushing enabled and accept the original record after the fix. Match 4,032 synthetic claims and reject 16 corruptions per host.
- [x] [Prove the general reuse criterion](../evidence/entity-resolution/reuse/production/MetricReuse.lean) and show why tolerance alone permits multiple distinct answers.
- [ ] Extend to a second metric only after defining its exact result, domain, undefinedness and comparison theorem. Keep its source checker independent of the proposing kernel.

## Warm Linux performance and numerical parity

[All 16 checks on #62](https://github.com/pvd232/viper/actions/runs/49604611490) and [all 16 on #63](https://github.com/pvd232/viper/actions/runs/49607411802) passed. The two changes applied cleanly together. The combined tree passed 109 focused tests and the local fast suite (1,149 passed, four skipped), replayed 25 Lean modules and reproduced the occurrence schema.

- [x] Compare four matched 32-request sessions on each platform. The [measurements and controls](../evidence/entity-resolution/reuse/platforms/README.md) isolate execution, reload and rendering. Linux spent 35.97 ms per warm sweep and the M1 spent 13.50 ms. The worker exchange alone took 12.19 and 3.38 ms in separate profiles. Moving Linux output to memory had little effect.
- [x] [Isolate CPU placement and reply processing](../evidence/entity-resolution/reuse/cores/README.md) on the same EPYC VM. Separating the workers reduced 28.94 ms to 25.61 ms. An independent plan digest experiment reduced 24.66 ms to 22.54 ms. Both comparisons include fresh execution, publication, authenticated reload and rendering.
- [x] Encode plans and records in schema order for the new library version. Recheck all bindings and words on both hosts. Eight owners per group reached 13.00 ms per Linux sweep at 104.01 ms per group.
- [x] **Reach 13.50 ms for one warm Linux request at the median.** [VIPER #62](https://github.com/pvd232/viper/pull/62) at `a713d15` reached 11.08 ms in paired runs and 12.08 ms in a separate width series. [Measurements, proof obligations and reproduction](../evidence/entity-resolution/reuse/frontier/README.md) include the remaining host gap.
- [x] Check all 171 fresh calls in both workers, authenticate reload, reject stale owners and changed checker files. Replay `Batch.reuse_observation`, `prediction_iff`, `body_reuse_iff` and `decode_reuse`. Measure the retained bytes for groups of 1–32 and on return to one.
- [x] [Isolate launch, initialization, scoring and first verification](../evidence/entity-resolution/reuse/frontier/first-request.md). Worker module initialization took 318 ms on Linux and 119 ms on M1 in the measurement process.
- [x] [VIPER #63](https://github.com/pvd232/viper/pull/63) at `45e3552` proves `dot_eq_dotLoop` and `checkRanges_eq`. The numerical check fell from 122 to 61 ms on Linux and 154 to 96 ms on M1. Check odd range boundaries, compare child CPU time and preserve the complete 171-word reference.
- [x] Pin the merged VIPER source archive and both checker identities together in BAMI. Keep each saved observation tied to its writing version.
- [ ] Reduce module initialization in isolated workers. Track warm p95 separately from the median. Linux p95 was 15.13 ms in the original paired run. Separate worker scoring, transfer and scheduling before changing the protocol.
- [x] [Prove portable cosine after typed resolution](../evidence/entity-resolution/reuse/portable/README.md). Replay all eight Lean modules on both hosts. Compare all 171 exact score words through the two-worker pilot on M1 and EPYC. Reject a synchronized wrong result on first certification and reuse.
- [x] Bind the portable checker to the frozen plan, verify both proposed words before publication and re-establish acceptance on independent reload. Keep the local BLAS metric distinct.
- [x] Compare local bitwise agreement and cross-host results separately. Both hosts matched all 43,776 local reference scores. Across hosts 138 of 171 pairs differed, with maximum absolute error 8.88 × 10⁻¹⁶. A separate multiply and sum experiment matched across these two hosts but changed 144 original scores per host. Record local BLAS and the exact portable policy separately.
- [ ] Inspect the restart distributions of the 51 pairs whose center similarity exceeded both within-cluster means. Preserve the selected IDs and original fit.

## Cold startup and repeated comparisons

[VIPER #60](https://github.com/pvd232/viper/pull/60) at [0fe4dd9](https://github.com/pvd232/viper/commit/0fe4dd9900a65b3a29de1b44f787497fcb521ffe) builds on [#58](https://github.com/pvd232/viper/pull/58). [Timings, source revisions and reproduction](../evidence/entity-resolution/reuse/startup/README.md) cover the complete saved-fit path. Both merged into the VIPER preview.

- [x] Remove compiler initialization from the checker. The Linux executable fell from 136,289,416 to 5,660,712 bytes. Replay 22 Lean modules and regenerate the observation schema on macOS and Linux. Preserve every admission, assignment, entry and result check.
- [x] Compare the text decoder to the prior checker and independent verdicts on 206 frames. Check all Unicode scalars and reject every altered block. Text decoding and actual execution remain trusted premises.
- [x] Keep receipt models outside the worker import path. Reuse a signature check only for byte-identical declarations, metric code and type source. Confirm 313 focused VIPER tests, 67 BAMI consumer tests in the adjusted scratch checkout and all three rendered policy reports. [#60 CI](https://github.com/pvd232/viper/actions/runs/49584246934).
- [x] Compare starting and final revisions directly. Eight successive requests took 15.07 s and 1.16 s, respectively. All 112,176 scores agreed with direct NumPy bit for bit.
- [x] Integrate VIPER #56, #57, #58, #60 and the [#59 clock fixture](https://github.com/pvd232/viper/pull/59) into [the preview branch](https://github.com/pvd232/viper/commit/9e7afc750506332cdeb43cf5974bcd487c2d866c). Each passed 16 CI checks.

## Successive diagnostic requests

[VIPER #58](https://github.com/pvd232/viper/pull/58) at [2f40617](https://github.com/pvd232/viper/commit/2f40617b45e3b9fd55cefc725425bc6d5c43b10c) adds an opt-in worker session to the 0.7.6b4 preview. Retain the trusted reference from the matching library version.

- [x] [Batch.run_append and anchored_iff](https://github.com/pvd232/viper/blob/2f40617b45e3b9fd55cefc725425bc6d5c43b10c/lean/Batch.lean) describe successive requests for one fixed, stateless metric and agreement with the initial bitwise result. Both workers still score every pair for each new owner.
- [x] Check fresh executions, ordered roles and keys, exact results, modified inputs, timeouts, crash cleanup and replay against the trusted reference. Lean replayed 22 modules on both platforms. All 127 focused Mac tests and 67 Linux consumer tests passed using the same scratch [test adjustment](../evidence/entity-resolution/reuse/batches/consumer-test.patch) as #57. [Parallel CI](https://github.com/pvd232/viper/actions/runs/49580052785).
- [x] [Time the complete path](../evidence/entity-resolution/reuse/sessions/README.md). Eight successive requests fell from 15.09 s to 1.98 s (7.61×). A warm sweep took 40.71 ms with both measurements, publication, authenticated reload and rendering. All 155,952 scores across the timed runs matched direct NumPy bit for bit.
- [x] Pin the reviewed VIPER source and matching checker in BAMI. Regenerate the default pair and the bitwise, absolute and attribution reports. Check each saved score against its plotted label.

## Reusing certified inputs across sweeps

[VIPER #57](https://github.com/pvd232/viper/pull/57) at [8436929](https://github.com/pvd232/viper/blob/84369298ae90e6ce64a1d8407405583d84f74f19/docs/explanation/lean-provenance.md) builds on #56. This review uses 0.7.6b3. A sweep here is one independent diagnostic run with a new measurement file. A finite group shares a frozen plan across two isolated workers.

| Objective | Lean result | Runtime check |
|---|---|---|
| Initialize once per worker | [Batch.reuse_eq, accept_iff and restore_order](https://github.com/pvd232/viper/blob/84369298ae90e6ce64a1d8407405583d84f74f19/lean/Batch.lean) | [Group tests](https://github.com/pvd232/viper/blob/84369298ae90e6ce64a1d8407405583d84f74f19/tests/test_bound_measurement.py) check actual calls, identity and rejection before publication. Rotating verification catches a shared call counter under bitwise comparison. |
| Generate the first Python schema | [Observation and project_iff](https://github.com/pvd232/viper/blob/84369298ae90e6ce64a1d8407405583d84f74f19/lean/Occurrence.lean) | CI regenerates the [observation model](https://github.com/pvd232/viper/blob/84369298ae90e6ce64a1d8407405583d84f74f19/src/viper/_occurrence.py) byte for byte. Each field comes from the original observation. |
| Keep measurement identity through selection | [MetricAddress.retained and project](https://github.com/pvd232/viper/blob/84369298ae90e6ce64a1d8407405583d84f74f19/lean/MetricAddress.lean) | [Catalog tests](https://github.com/pvd232/viper/blob/84369298ae90e6ce64a1d8407405583d84f74f19/tests/test_inspection.py) preserve the run, attempt, stage, file and original ordinal across filtering and pagination. Keep the authenticated file reference with the address. |
| Check stage consumption | [StageProvenance](https://github.com/pvd232/viper/blob/84369298ae90e6ce64a1d8407405583d84f74f19/lean/StageProvenance.lean) | [18 comparisons](https://github.com/pvd232/viper/blob/84369298ae90e6ce64a1d8407405583d84f74f19/tests/test_stage_provenance.py) cover order, earlier producers, exact outputs and invocation records. Python checks the actual authenticated files. |

[Linux comparison and reproduction](../evidence/entity-resolution/reuse/batches/README.md) · 19.66× higher throughput at 32 sweeps versus separate VIPER launches. Every one of the 172,368 checked scores matched the direct NumPy reference bit for bit. The result covers this fixed plan and CPU. The agreement policy applies to every new pair of outcomes. Preparation reuse still assumes stable inputs and a stateless metric.

All [16 CI checks](https://github.com/pvd232/viper/actions/runs/49570683434) passed. Lean replayed 22 modules. The unit and contract job passed 1,149 tests plus 18 subtests, with 4 skips and 517 deselections. The focused Mac suite passed 184 tests. The Linux BAMI suite passed 67 tests in a scratch copy with a [test-only edit](../evidence/entity-resolution/reuse/batches/consumer-test.patch). BAMI #8 subsequently adopted the new format.

**Integration** · The preview now includes #56, #57, #58 and #60. Use the matching library version for each stored run. Refresh the derived catalog with `catalog-refresh`. Cross-run pointers and benchmark aggregates remain future Lean work.

## Packed diagnostics and visualization

**Initial implementation.** [VIPER #56](https://github.com/pvd232/viper/pull/56) at `6aa235d` and [BAMI #8](https://github.com/pvd232/bami/pull/8) at `504b98a` implement the [packed prototype](https://github.com/pvd2112/viper/commit/bdb959aff158fd0293a4fd5130f61596abe8fc10) in the verified diagnostic path. The diagnostic belongs to the VIPER library version that wrote it. Reject older metric plans with missing signatures and require the pinned checker on reload.

| Step | Acceptance evidence | Status |
|---|---|---|
| Freeze and check the complete plan | `MetricSignature.checkAll_iff` covers every ordered assignment. A wrong final role or an inadmissible pair permits zero calls. | Passed |
| Encode and certify once per worker | `Codec.frame_roundtrip`, `Codec.encoded_ER01`, `Probe.header_roundtrip` and `Probe.packed_entry_eq` connect the bytes to complete coverage and slot reuse. Test independent axes, witnesses, truncated frames, stale replies and process exit. | Passed |
| Execute and reload | `entryFromBank_eq`, `repeat_eq`, `accept_iff` and `compare_representatives_iff` support immutable reuse. Keep separate executions and every original field, role, key, row, outcome and ordinal. | Passed |
| Render from the original measurement | Reload the recorded diagnostic and compare each plotted field and full precision score with its original occurrence. Show undefined outcomes explicitly. | Passed |
| Quantify the benefit | Check every saved pair against direct float64 arithmetic and separate preparation, repeated scoring, two-worker execution, reload and rendering. | Passed |

Independent numerical policies stay explicit. A successful check of one pair gives no coverage for other keys. The trusted runtime still owns source authentication, faithful encoding, actual argument delivery and rendering. Human review precedes integration.

[All 171 results](https://github.com/pvd232/bami/blob/504b98af7b51b7d1c39bc0b8194508f868efcf78/reports/verified-centers-2026-12-15/README.md) matched direct NumPy bit for bit on the saved fit. [Execution and reload](../evidence/entity-resolution/reuse/packed/README.md) fell from 75.938 s to 2.152 s. Both numbers include independent measurement and verification. The plot takes another 5.08 ms.

All 16 VIPER CI checks passed, including eight integration shards. Lean replayed 18 modules. The local VIPER check passed 1,147 tests with 4 skipped and 505 deselected. The Linux VM passed all 67 BAMI tests, the default comparison and all three policies for the full fit. The affected BAMI type check reported only a PyYAML stub warning. The wider check still reports errors in unrelated scripts.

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

## Reuse and parity

| Claim | Lean result | Runtime evidence |
|---|---|---|
| Reuse a checked row | [`inherited_hits` and `entryFromBank_eq`](https://github.com/pvd2112/viper/blob/7d546095e418ac765025c75db227572f5229ac87/lean/CertifiedEntry.lean) | A new assignment still requires ordered roles, keys, scope and the joint rule. The first runtime checks each distinct assignment independently. |
| Freeze one assignment | [`frozen_inputs` and `repeat_eq`](https://github.com/pvd2112/viper/blob/7d546095e418ac765025c75db227572f5229ac87/lean/Diagnostic.lean) | [The worker](https://github.com/pvd2112/viper/blob/7d546095e418ac765025c75db227572f5229ac87/src/viper/_workers/diagnostic.py) retains a private tuple. [Entry tests](https://github.com/pvd2112/viper/blob/7d546095e418ac765025c75db227572f5229ac87/tests/test_bound_measurement.py) check object identity and order and reject an unsafe second projection. Each worker initializes independently. |
| Change the computation | [`replacement_iff`](https://github.com/pvd2112/viper/blob/7d546095e418ac765025c75db227572f5229ac87/lean/Diagnostic.lean) | The replacement needs the declared relation on reachable inputs. [BAMI](https://github.com/pvd232/bami/blob/ed1bc66fa45e171ecc5710ce971142383042ff53/src/bami/diagnostics/center_cosine.py) reuses float64 conversion and norms with the scalar dot product in its original order. |
| Retain each execution | [`accept_iff` and `two_wrong_rejected`](https://github.com/pvd2112/viper/blob/7d546095e418ac765025c75db227572f5229ac87/lean/Diagnostic.lean) | [Verification tests](https://github.com/pvd2112/viper/blob/7d546095e418ac765025c75db227572f5229ac87/tests/test_bound_verification.py) reject two matching wrong assignments and substituted fields before numerical comparison. |
| Compare once | [`first_iff` and `compare_representatives_iff`](https://github.com/pvd2112/viper/blob/7d546095e418ac765025c75db227572f5229ac87/lean/Diagnostic.lean) | Each binding and outcome pair contributes one numerical check. The verifier validates every occurrence. A new word or binding receives a fresh decision. |

**Portable cosine** requires the unique source-derived outcome. **Bitwise** compares the two local finite binary64 words including signed zero. **Absolute** allows at most 10⁻¹² with zero relative tolerance. **Attribution** requires eligible outcomes and exact provenance while leaving scalar agreement unspecified. Every policy requires the same correct assignment and the same input-derived undefinedness. The formal entry theorem assumes faithful decoding, stable objects and a trusted executor. The runtime tests exercise those premises.

## Executed review

The saved fit produced **0.8998083548180015** for IDs 13 and 15, rows 7 and 8. Both independent executions had identical binary64 words on this host. The archived reference **0.8998083548180011** differs by about 4.44 × 10⁻¹⁶. The historical comparison meets the absolute bound. A separate direct NumPy check matched all 171 distinct pairs bit for bit in the tested runtime. Full certification accepted 19 keys and rejected an omitted key.

All 16 GitHub checks passed on [VIPER #54](https://github.com/pvd232/viper/pull/54/checks). The CPU VM ran Python 3.14.6, NumPy 2.5.5 and Lean 4.28.0. Lean replayed 16 modules. The VIPER focused run passed 337 tests and 7 subtests. The unit and contract suite passed 1,147 tests and 18 subtests with 4 skips. The full BAMI run passed 65 tests including the 49 program tests. Counts overlap.

Each row identifies a separate [offline diagnostic](https://github.com/pvd232/bami/blob/ed1bc66fa45e171ecc5710ce971142383042ff53/scripts/verify_center_cosine.py) with ten measured occurrences and ten independent verification observations. The owner references and raw payloads remain outside Git.

| Policy | Original diagnostic run | SHA-256 of the observation record |
|---|---|---|
| bitwise | `01M9WAVPGHX4VTFV5TN4Q1MVWZ` | `f0efd965058b7c786244a359e5a7aa38148d3c9849328fc0328d6d207a0f50f6` |
| absolute | `01M9WAVTGCQYX81E07XTRJDBP6` | `48be0ec2a746b371f48b37b90a16646a0442e06492d1e769053c0cedae92eac3` |
| attribution | `01M9WAVZP81P95QKE7BB26NDMJ` | `8c1e996f2e2314a27b407a68766e3aff37fe9b9d4dd6c96b73db338c2c20f089` |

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
| [ER-PB-04](#4-mandatory-signatures) | ER-05 | Complete | [VIPER #54](https://github.com/pvd232/viper/pull/54) checks ordered roles and the joint rule. |
| [ER-PB-05](#5-bound-measurements) | ER-06 | Complete | [Checked delivery and occurrence identity](https://github.com/pvd2112/viper/blob/7d546095e418ac765025c75db227572f5229ac87/tests/test_bound_measurement.py). |
| [ER-PB-06](#6-independent-verification) | ER-07, ER-08 | Complete | [Independent verification and failure cases](https://github.com/pvd2112/viper/blob/7d546095e418ac765025c75db227572f5229ac87/tests/test_bound_verification.py). |
| [ER-PB-07](#7-saved-fit-diagnostic) | ER-AC-01 | Complete | [Reload the pair and check all 19 keys](https://github.com/pvd232/bami/blob/ed1bc66fa45e171ecc5710ce971142383042ff53/tests/programs/test_bound_cosine.py). |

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

In [MetricSignature.lean](https://github.com/pvd232/viper/blob/046eb0a7df24cc89e31149c1f061e97cb38776c3/lean/MetricSignature.lean), `eligible_iff` relates the role and key check to `Delivery.Call.Eligible`. `authorization_iff` additionally requires a matching callable, successful batch verification and an exact projection of the observed arguments. ER-PB-05 checks that handoff in the actual worker.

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

On the verified VIPER integration revision run `make check` in its activated environment. Follow the [review setup](https://github.com/pvd232/bami/blob/d2641ae8e8465c1a3cb61b873b367467b67db380/README.md#verified-center-comparison) and verify the import location before the final check. Use the recovered run directory containing `gpu/experiments` and `stages`. Phase 7 must fail explicitly on missing input, a digest mismatch, a skipped saved-run case or an unresolved receipt. The offline fit alone establishes a numeric reference. Reconstruct original producer evidence from the immutable run and its authorized store if the local recovery copy lacks metadata.

```bash
uv sync --locked
export PYTHONPATH="$PWD/src"
uv run --locked python -m bami.diagnostics.checker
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
