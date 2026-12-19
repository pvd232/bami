# CNMF-01 — Split-restart development recovery

[Parent protocol](../cnmf_ablation/JOURNAL.md#common-protocol-and-endpoints) · [Frozen full-bank memberships](../cnmf_filter_consensus/JOURNAL.md).

## Design and time box

Prespecify 32 unique complementary six-by-six partitions by sampling the canonical 462-partition inventory with Python Random(9), before first evaluation. See `SCREEN_INDICES` in the implementation; all four density conditions use the same partition. Each half recomputes its densities using only that half, with L=max(1,floor(0.3×6))=1, the frozen absolute thresholds, K=30, ten matched-seed starts, and independently checked final centroid rounding, assignments and inertia. Apply 10c ≥ 42 for 70% coverage of six restarts. The other half plays no role in fitting or filtering. Reuse each fit for both coverage policies.

For retained center sets A and B, let M be a maximum-sum one-to-one true cosine matching. Recovery = sum of cosine over M / max(|A|, |B|); matched-only cosine divides by |M|. Unmatched centers receive zero credit. Exact cosine intervals and a conservative assignment-dual check are computed from original rounded centers. VIPER certifies arithmetic of interval endpoint means. Independent Lean replay of assignment optimality and complete split inventory is still an outstanding gate; this implementation uses the existing Python interval-dual verification rather than claiming a Lean proof of the whole matching.

Run one split per VIPER execution for durable publication and resumability. Benchmark split index 0 first and use observed fit, verification, and publication time to budget the remaining 31; target 30–90 minutes initial allocation, preserve completed split identities and report any missing ones. Neither the benchmark nor an incomplete screen can be treated as a final recovery estimate. Do not shorten ten-start fitting or change thresholds based on observed scores.

## Execution

```bash
VIPER_PROGRESS=1 uv run --locked python -u scripts/cnmf_split_recovery.py --split 0
```

Each split stores all half densities, original candidate identities, all starts, exact selected inertia, cluster counts and pair enclosures. Record run references and elapsed time here after successful publication.

## Results

Pending.
