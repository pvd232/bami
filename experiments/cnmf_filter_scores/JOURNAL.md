# CNMF-01 — Mask-aware cosine endpoint replay

19 December 2026. [Design](../cnmf_ablation/JOURNAL.md#cnmf-01--density-filtering--restart-coverage) · [Frozen fits](../cnmf_filter_consensus/JOURNAL.md).

The four archived clusterings and calibrated density enclosures define eight density × coverage arms. No NMF or clustering fit is repeated. Each candidate retains its original zero-based restart and component identity. The full inventory consists of all unordered cluster pairs and unordered restart pairs where both clusters occur in both restarts. Compute each Cartesian group-pair cosine, equal-weight within-cluster restart-pair means, and the same-minus-swapped gap. See the parent journal for formulas. Excluded candidates have label -1 (sentinel 30 in the checker). The coverage criterion is 10c ≥ 84. Both the complete and coverage-restricted populations are recorded; denominators can differ.

The Python evaluator and standalone Lean checker independently recompute all gaps from the stored binary32 words. The latter shares one exact pair grid across the four arms; its density-mask checks use the prior independently verified density enclosures. The Lean cosine interval arithmetic and gap containment theorems support the arithmetic; the executable independently reconstructs membership and eligible tuple inventories. VIPER certifies scalar interval endpoint averages and positive rates. The producer digest, checker digests, and exact inventory accompany the result. This comparison concerns the archived development bank only; split recovery and independent confirmation remain separate gates.

## Time budget

Budget ten minutes for implementation, launch, and endpoint review; avoid a second fitting run solely to measure these fixed memberships. Preserve failures if the available VM expires. For the split-restart experiment, benchmark one complete complementary split across density settings before budgeting the 32-split screen. Carry all required arms forward unless explicitly recorded as deferred rather than silently shortening the design.

## Results

Run `01MA7DYA6FS83MS5399D55VHCS` preserved a failed attempt: the native score computation reached the independent checker, which rejected the flat JSON packet. Direct parser inspection established the required nested tuple representation. The repaired launcher uses `cnmf_filter_scores_v2` to preserve the immutable first plan. No numerical methodology or inputs changed. The corrected run is pending.
