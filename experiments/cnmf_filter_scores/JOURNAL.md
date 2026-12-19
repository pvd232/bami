# CNMF-01 — Mask-aware cosine endpoint replay

19 December 2026. [Design](../cnmf_ablation/JOURNAL.md#cnmf-01--density-filtering--restart-coverage) · [Frozen fits](../cnmf_filter_consensus/JOURNAL.md).

The four archived clusterings and calibrated density enclosures define eight density × coverage arms. No NMF or clustering fit is repeated. Each candidate retains its original zero-based restart and component identity. The full inventory consists of all unordered cluster pairs and unordered restart pairs where both clusters occur in both restarts. Compute each Cartesian group-pair cosine, equal-weight within-cluster restart-pair means, and the same-minus-swapped gap. See the parent journal for formulas. Excluded candidates have label -1 (sentinel 30 in the checker). The coverage criterion is 10c ≥ 84. Both the complete and coverage-restricted populations are recorded; denominators can differ.

The Python evaluator and standalone Lean checker independently recompute all gaps from the stored binary32 words. The latter shares one exact pair grid across the four arms; its density-mask checks use the prior independently verified density enclosures. The Lean cosine interval arithmetic and gap containment theorems support the arithmetic; the executable independently reconstructs membership and eligible tuple inventories. VIPER certifies scalar interval endpoint averages and positive rates. The producer digest, checker digests, and exact inventory accompany the result. This comparison concerns the archived development bank only; split recovery and independent confirmation remain separate gates.

## Time budget

Budget ten minutes for implementation, launch, and endpoint review; avoid a second fitting run solely to measure these fixed memberships. Preserve failures if the available VM expires. For the split-restart experiment, benchmark one complete complementary split across density settings before budgeting the 32-split screen. Carry all required arms forward unless explicitly recorded as deferred rather than silently shortening the design.

## Results

Run `01MA7DYA6FS83MS5399D55VHCS` preserved a failed attempt: the native score computation reached the independent checker, which rejected the flat JSON packet. Direct parser inspection established the required nested tuple representation. The repaired launcher uses `cnmf_filter_scores_v2` to preserve the immutable first plan. No numerical methodology or inputs changed. The corrected run is pending.

## Verified cosine results

Run `01MA7E5RVV2ARPWDS6ND469AGE`, experiment `cnmf_filter_scores_v2`, variant `remove_intercept_clip`, revision `9f804fafad8073930b23c44a614d19a8b79a23e5`, stage `compare_filters`, output `scores`. VIPER reported **Run verified** at 2m12s. The verified output was read back on the GPU before lease expiry. Full cloud publication had reached 22/28 snapshots (29.2 MiB) at the last progress check; the VM's SSH connection closed during publication, so complete remote publication remains to be confirmed. The exact retrieved summary, digest and metric references are recorded in [verified_summary.json](verified_summary.json).

- Serialized score artifact SHA-256: `47a8f7bf961337692eacd98e717665b8b84480135c3f3a9229d6a47009d08670`
- Lean checker SHA-256: `6bcf46cb8ab3cc53efa1b89dc3cbf70c7603317f6801a678fe3938e423f3b931`

| Density | Coverage | Clusters | Eligible tuples | Mean separation | Mean consistency | Positive gaps |
|---|---|---:|---:|---:|---:|---:|
| unfiltered | all | 30 | 17,622 | 0.621861 | 0.791656 | 17596/17622 |
| unfiltered | covered | 25 | 15,733 | 0.630547 | 0.807090 | 15710/15733 |
| primary | all | 30 | 14,739 | 0.667496 | 0.841780 | 14738/14739 |
| primary | covered | 23 | 13,002 | 0.672519 | 0.845671 | 13001/13002 |
| aggressive | all | 30 | 11,646 | 0.710884 | 0.861501 | 11646/11646 |
| aggressive | covered | 20 | 8,815 | 0.725433 | 0.879135 | 8815/8815 |
| conservative | all | 30 | 15,750 | 0.653209 | 0.818944 | 15739/15750 |
| conservative | covered | 26 | 14,847 | 0.656113 | 0.825157 | 14836/14847 |

All four conditions' density and coverage masks, complete eligible tuple inventories, true cosine interval bounds, and signs matched the independent Lean calculation. VIPER certified the means of the rational endpoints and positive rates. None of the eight populations contained exact ties. The eligible comparison count changes across conditions; comparisons therefore represent arm-specific populations rather than a paired estimate of treatment effect.

The aggressive condition with coverage produces the highest observed separation (0.725433 versus 0.630547 in the unfiltered coverage reference, +0.094886) and consistency (0.879135 versus 0.807090), but excludes 20% of candidates and retains five fewer clusters. The primary condition improves separation by 0.041972 while retaining 23 clusters; conservative filtering improves separation by 0.025566 and retains 26. These are descriptive within-bank gains. Selection requires split recovery, retained program support, and downstream fidelity, and cannot be made from the conditional separation means alone.

## Next gate and resource decision

[Split-restart screen](../cnmf_split_recovery_screen/JOURNAL.md) is implemented and committed as a one-run-per-split design. Benchmark its first split on a renewed GPU, then allocate remaining work based on measured end-to-end cost. Do not start a multi-hour NMF factorial on a lease close to scheduled deletion. CNMF-02 and other high-priority refits remain open; no observed results or confirmation claims exist for them in this tranche. The original input was copied to the Mac staging directory and authenticated against the frozen signature before the VM lease ended.
