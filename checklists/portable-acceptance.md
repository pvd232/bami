# BAMI scientific acceptance checklist

[Contract](../contracts/portable-acceptance.md) · [Typed workspace](portable-acceptance.toml) · [Original checklist](portable-metrics.md)

Use this private checklist for W3. The Amendment A candidate VIPER package with canonical digest `8e9369f62940e1ec72b4701f063e619c7d37a2254538657bace24742351bb3a4` defines the external IDs. Pin the eventual implementation and matching proof builds separately.

The approved compiler revision `e5bc445782b172f90362192e3292e5c337d8ed20ae52c82fa616b94fa88048bd` supersedes `92d1ef118bcf000171cfe0bb065000a833eb64a659d84dccee5f3dade52a1395`. The approval covers independent execution, verified loads and audit in PB-04. PB-06 owns automatic plan selection and exact expression replay. Amendment A adds four obligations for metric selection, diagnostic membership, exact summary values and report projection. Its candidate digest above stays separate from the approved baseline. The paper run uses the lower-level checked expression interface. General standalone API-02 coverage remains a later deliverable.

## External evidence and order

| W3 step | Dependency in VIPER | Evidence required |
|---|---|---|
| BAMI-PM-05 | PROJ-01 | Compare complete membership and labels with the pinned fit. |
| BAMI-REF-01 | Independent oracle | Preserve the exact reference and rounding counterexample. |
| BAMI-CSE-01 | CSE-01 through CSE-05 and GPU-02 | Count work and original uses independently in both processes. |
| BAMI-PM-09 | Existing PM-08, GPU-03, FE-05, FE-06, CERT-01 and ROUTE-03 | Earlier host and report results remain provisional. Recheck 171 baseline cosines and 1,978 comparisons on both CPU hosts. |
| BAMI-GPU-01 | GPU-04 through GPU-06 and BE-01 | Run the real panel and verify all device traces, timings and answers. |
| REPORT-01 | MR-01, DIAG-01, DIAG-02, RPT-01 and ROUTE-03 via BAMI-PM-09 | Reload every contributing result and verify summaries and plotted values. |
| BAMI-PERF-01 | PERF-01 after API-03, CERT-01 and BE-02 | Lock old and current builds, raw arrays, studies and required cases before the first experiment. |
| BAMI-PERF-02 | OPT-01 through OPT-04, PERF-02 and PERF-03 | Submit measured rows before the VIPER verdicts. Check the finalized receipts independently after those verdicts. |

Run the typed tests under `tests/programs/` and the planned `scripts/verify_portable_acceptance.py` for saved data. Separate the device benchmark in `scripts/benchmark_portable_acceptance.py`. Record every command, result, skip, review and immutable receipt. Use the existing PM prefixes for those steps and the full requirement ID for additional commits. Include the isolated application diff in the joint review before integration.

The controller can schedule independent work while a dependency is open. A missing hardware or checker receipt keeps only affected claims open. The generated status reflects local declaration state. The joint decision also requires the external evidence above.

### Certification evidence

Follow each linked requirement to its target and verifier IDs in the [contract table](../contracts/portable-acceptance.md#1-status). Apply the [proof, production and replay checks](../contracts/portable-acceptance.md#lean-certification) to every row. Use the existing receipt for each linked rule. All certification targets start open. A missing proof, unresolved premise, incomplete correspondence, stale dependency or missing runtime result blocks closure. Identify affected downstream rows and revalidate them through the same checks. Keep prior approvals bound to their original revision.

## Evidence-derived checklist

<!-- contract-protocol:generated:start -->
**Resume here:** [Resume at W3-PB-02](../contracts/portable-acceptance.md#w3-pb-02)


### Phase 1: Authenticated selection

| Requirement | Status | Contract | PairBlocks | Dependencies |
|---|---|---|---|---|
| <nobr><code>BAMI-PM-05</code></nobr> | complete | [portable-acceptance](../contracts/portable-acceptance.md#bami-pm-05) | <nobr><code>W3-PB-01</code></nobr> | None |

### Phase 2: Independent reference and workload

| Requirement | Status | Contract | PairBlocks | Dependencies |
|---|---|---|---|---|
| <nobr><code>BAMI-REF-01</code></nobr> | in_progress | [portable-acceptance](../contracts/portable-acceptance.md#bami-ref-01) | <nobr><code>W3-PB-02</code></nobr> | <nobr><code>BAMI-PM-05</code></nobr> |
| <nobr><code>BAMI-CSE-01</code></nobr> | in_progress | [portable-acceptance](../contracts/portable-acceptance.md#bami-cse-01) | <nobr><code>W3-PB-03</code></nobr> | <nobr><code>BAMI-PM-05</code></nobr> |

### Phase 3: Host acceptance

| Requirement | Status | Contract | PairBlocks | Dependencies |
|---|---|---|---|---|
| <nobr><code>BAMI-PM-09</code></nobr> | planned | [portable-acceptance](../contracts/portable-acceptance.md#bami-pm-09) | <nobr><code>W3-PB-04</code></nobr> | <nobr><code>BAMI-REF-01</code></nobr>, <nobr><code>BAMI-CSE-01</code></nobr> |

### Phase 4: Device evidence and reports

| Requirement | Status | Contract | PairBlocks | Dependencies |
|---|---|---|---|---|
| <nobr><code>BAMI-GPU-01</code></nobr> | planned | [portable-acceptance](../contracts/portable-acceptance.md#bami-gpu-01) | <nobr><code>W3-PB-05</code></nobr> | <nobr><code>BAMI-PM-09</code></nobr> |
| <nobr><code>REPORT-01</code></nobr> | planned | [portable-acceptance](../contracts/portable-acceptance.md#report-01) | <nobr><code>W3-PB-06</code></nobr> | <nobr><code>BAMI-PM-09</code></nobr> |

### Phase 5: Frozen application reference

| Requirement | Status | Contract | PairBlocks | Dependencies |
|---|---|---|---|---|
| <nobr><code>BAMI-PERF-01</code></nobr> | planned | [portable-acceptance](../contracts/portable-acceptance.md#bami-perf-01) | <nobr><code>W3-PB-07</code></nobr> | <nobr><code>BAMI-GPU-01</code></nobr>, <nobr><code>REPORT-01</code></nobr> |

### Phase 6: Recheck optimized application

| Requirement | Status | Contract | PairBlocks | Dependencies |
|---|---|---|---|---|
| <nobr><code>BAMI-PERF-02</code></nobr> | planned | [portable-acceptance](../contracts/portable-acceptance.md#bami-perf-02) | <nobr><code>W3-PB-08</code></nobr> | <nobr><code>BAMI-PERF-01</code></nobr> |
<!-- contract-protocol:generated:end -->

## Amendment A · W3-PB-06

- Compare 51 pair groups and twelve omission groups with the pinned comparison inventory.
- Bind both questions to the same authoritative measurement map, then audit their saved selections against that map.
- Reopen both views in a fresh process. Check the summary IDs, exact decisions, exclusions and denominator of each displayed group.
- Retain provisional status until the full BAMI-PM-09 and REPORT-01 gates pass on the integrated revision.
