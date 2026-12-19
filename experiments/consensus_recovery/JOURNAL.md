# Split-half recovery of K562 control programs

**19 December 2026** · [VIPER run `01MA6FDXBCJQVDNTKXNDSXEBKK`](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/experiments/consensus_recovery/runs/six_vs_six/01MA6FDXBCJQVDNTKXNDSXEBKK/resolved.yaml) · [Experiment specification](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/experiments/consensus_recovery/runs/six_vs_six/01MA6FDXBCJQVDNTKXNDSXEBKK/spec.yaml) · [Results](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/reports/consensus-recovery-2026-12-19/results.json)

**Keep all 19 original program identities provisional.** Matched programs had similar gene weights, yet the two halves frequently recovered different numbers of programs. In at least one half, programs 7 and 21 pointed to the same retained center in 357 of 462 splits. Programs 13 and 15 did so in 391 splits. These [counts](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/reports/consensus-recovery-2026-12-19/results.json) alone give insufficient grounds to merge either pair.

## Question and hypothesis

Question: How reliably do six NMF restarts recover the same programs as the complementary six when each half learns its own consensus clusters?
Hypothesis: If two original programs are separately recoverable, their nearest retained centers should be distinct within each half and align across halves. This is a descriptive check of identity stability.

## Inputs and provenance

Run ID: `01MA6FDXBCJQVDNTKXNDSXEBKK`

- Input: archived control-program fit from run `01M9T4BSFRVMK5YZMV0935DDT6`, linked in the methods below.

## Comparison and methods

Baseline: The [archived control fit](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/experiments/bami_preparation/runs/baseline/01M9T4BSFRVMK5YZMV0935DDT6/resolved.yaml) supplied 12 restarts × 30 normalized binary32 candidate programs, each with 2,000 gene weights.
Changed variable: Membership in the two six-restart halves.
Held constant: Control cells, gene panel, preprocessing, fitted NMF candidates, joint stopping rule and clustering settings. We reused the [pinned fit](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/src/bami/diagnostics/restart_panel.py) throughout.

1. Enumerate [every unordered split](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/src/bami/diagnostics/consensus_recovery.py) once by placing restart index 0 on the left. This gives 462 splits and 924 distinct six-restart subsets.
2. [Cluster each half separately](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/src/bami/diagnostics/recovery_stage.py#L22-L47). Run [Lloyd K-means](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/src/bami/data/control_programs.py#L610) on 180 candidates with 30 centers, ten starts, seed 0, tolerance 0.0001 and up to 300 iterations per start. Retain each cluster represented in at least five of six restarts (70% cutoff).
3. [Maximize total cosine](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/src/bami/diagnostics/consensus_matching.py#L143-L156) over one-to-one matches between the two retained sets. Every center on the smaller side receives a match. The original program IDs play no role in this assignment.
4. After fixing the assignment, [locate each original reference](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/src/bami/diagnostics/consensus_matching.py#L117-L131) independently by its highest cosine to a retained center in each half. There is no minimum similarity threshold. Two references may choose the same center. Cluster numbers are local to each half.

## Observations

ID: partition-count
Metric: completed_partitions
Stage: build_matches
The [build measurement](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/experiments/consensus_recovery/runs/six_vs_six/01MA6FDXBCJQVDNTKXNDSXEBKK/attempts/1/measurements/build_matches.completed_partitions.jsonl) records **462** completed partitions.

ID: matched-similarity
Metric: mean_matched_cosine
Stage: measure_recovery
The [mean matched cosine](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/experiments/consensus_recovery/runs/six_vs_six/01MA6FDXBCJQVDNTKXNDSXEBKK/attempts/1/measurements/measure_recovery.mean_matched_cosine.jsonl) was **0.9008624322054652**. For each split, divide the sum of matched cosines by the smaller retained count, then weight splits equally.

ID: recovery
Metric: mean_recovery
Stage: measure_recovery
[Mean recovery](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/experiments/consensus_recovery/runs/six_vs_six/01MA6FDXBCJQVDNTKXNDSXEBKK/attempts/1/measurements/measure_recovery.mean_recovery.jsonl) was **0.8045906594533448**. Dividing the same sum by the larger count gives unmatched centers zero credit. The [split distribution](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/reports/consensus-recovery-2026-12-19/results.json) had median 0.8120046113539476 and range 0.61185469982334–0.9161127387709609.

ID: size-agreement
Metric: equal_count_share
Stage: measure_recovery
The halves retained equal numbers of programs in [60 of 462 splits](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/experiments/consensus_recovery/runs/six_vs_six/01MA6FDXBCJQVDNTKXNDSXEBKK/attempts/1/measurements/measure_recovery.equal_count_share.jsonl), or **10/77 (12.99%)**. Equal counts alone say nothing about identity.

### Retained centers and assignment quality

Across [all 924 halves](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/reports/consensus-recovery-2026-12-19/results.json), 970 of 16,892 centers were unmatched (5.74%). Of 7,961 assigned pairs, 5,161 were mutual nearest neighbors (64.83%). Pooling both directions, the mean difference between the highest and second-highest opposite-half cosine was 0.0906965841753916. These are pooled counts and margins. The two means above give each split equal weight.

| Retained centers | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 | 24 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Halves | 1 | 3 | 9 | 45 | 85 | 148 | 216 | 194 | 132 | 61 | 22 | 7 | 1 |

### Which original identities reappear?

The [classification rule](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/src/bami/diagnostics/consensus_matching.py#L117-L131) assigns one outcome per pair per split, in priority order. **Shared** means both references select one center in either half or both. Otherwise the references select distinct centers in both halves. **Aligned** means both matches preserve their reference identities. **Exchanged** means the assignment reverses both identities. **Other** covers every remaining case, including partial alignment, matches to different centers and unmatched centers.

The four count columns reproduce the [reported outcomes](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/reports/consensus-recovery-2026-12-19/results.json) and sum to 462 in each row. The cosine column compares the two original full-fit program vectors using the [stored reference rows](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/src/bami/diagnostics/recovery_stage.py#L22-L47) and [cosine enclosure calculation](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/src/bami/diagnostics/consensus_matching.py). It describes their initial similarity and never enters the matching objective.

| Original IDs | Original cosine | Aligned | Shared | Exchanged | Other |
| --- | ---: | ---: | ---: | ---: | ---: |
| 7/21 | 0.8835448746089903 | 71 | 357 | 0 | 34 |
| 13/15 | 0.8998083548180013 | 13 | 391 | 3 | 55 |
| 19/20 | 0.7357073520109431 | 98 | 1 | 0 | 363 |

**How often did the references share a center within a single half?** I recounted the [saved reference assignments](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/reports/consensus-recovery-2026-12-19/partitions.jsonl.gz) in consecutive pairs of columns of `reference_left` and `reference_right`, ordered 7, 21, 13, 15, 19, 20. Count equal row indices within each half. Each split with equality on both sides contributes two shared halves and one shared split.

| Original IDs | Exactly one half | Both halves | Shared splits / 462 | Shared halves / 924 |
| --- | ---: | ---: | ---: | ---: |
| 7/21 | 261 | 96 | 357 (77.27%) | 453 (49.03%) |
| 13/15 | 256 | 135 | 391 (84.63%) | 526 (56.93%) |
| 19/20 | 1 | 0 | 1 (0.22%) | 1 (0.11%) |

**What happened in “other”?** For each such split, count how many of the two expected left-to-right edges occur in `matches`. Separately, check whether all four selected centers occur on their respective sides of the assignment. These two breakdowns of the [same rows](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/reports/consensus-recovery-2026-12-19/partitions.jsonl.gz) each sum to the “other” count. Adding across breakdowns would double-count splits.

| Original IDs | Other | One expected edge | Neither edge | All four matched | At least one unmatched |
| --- | ---: | ---: | ---: | ---: | ---: |
| 7/21 | 34 | 27 | 7 | 31 | 3 |
| 13/15 | 55 | 25 | 30 | 45 | 10 |
| 19/20 | 363 | 239 | 124 | 291 | 72 |

### Worked example from the first partition

The [first record](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/reports/consensus-recovery-2026-12-19/partitions.jsonl.gz) splits restart indices 0–5 from 6–11. The halves retained 17 and 18 centers respectively. To read the local cluster IDs below, index each side’s `retained` array with its reference row. The cosines to the original programs come from reconstructing the [two fits](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/src/bami/diagnostics/recovery_stage.py) and checking their center digests against that record. Values here round to six decimals.

| Original ID | Left cluster | Left cosine | Right cluster | Right cosine |
| --- | ---: | ---: | ---: | ---: |
| 7 | 8 | 0.972531 | 1 | 0.960413 |
| 21 | 8 | 0.836730 | 20 | 0.916152 |
| 13 | 1 | 0.940611 | 11 | 0.944333 |
| 15 | 1 | 0.936946 | 11 | 0.894011 |
| 19 | 0 | 0.934656 | 8 | 0.914680 |
| 20 | 28 | 0.966292 | 21 | 0.961437 |

Programs 7 and 21 share left cluster 8 only. Programs 13 and 15 share left cluster 1 and right cluster 11. Programs 19 and 20 select distinct centers on both sides. Their expected edges were 0 → 8 and 28 → 21. The global assignment chose 0 → 23 and 28 → 20. That is “other” with neither expected edge.

## Interpretation and decision

Supports: matched-similarity, recovery, size-agreement
High cosine among assigned pairs coexists with variation in program count and identity. Even 19/20, distinct in 923 of 924 halves, aligned in only 98 of 462 splits. Keep all 19 original IDs for downstream work and flag 7/21 and 13/15 as difficult to resolve under this procedure.

Limitations: The halves share cells, preprocessing and NMF fitting history. The 462 partitions overlap extensively. Their frequencies describe this fitted panel. A shared nearest center could reflect loss at the coverage filter, shifting weights or limited resolution with six restarts. The analysis establishes neither biological equivalence nor a statistical test of indistinguishability.

## Evidence and verification scope

The [run report](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/reports/consensus-recovery-2026-12-19/README.md) records 7 minutes 2 seconds including publication and 15 passing targeted tests. The build used CPU clustering, NVIDIA L4 binary64 cosine proposals and SciPy assignment. The [checker](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/src/bami/diagnostics/consensus_matching.py) bounded cosines from binary32 coordinates and checked assignment optimality with adverse bounds and a feasible dual. [CPU replay](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/scripts/recovery_paper.py) agreed on all recorded partition fields, including 154,278 cosine scores. Replay uses the same implementation and checks device consistency.

[VIPER’s diagnostic](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/src/bami/diagnostics/recovery_stage.py) consumes the build’s partition count through the declared input. The [Lean specifications](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/lean/Bami/Metrics/Recovery.lean) cover count arithmetic, the equal-count fraction and means from supplied exact sums of binary64 split scores. Clustering, construction of those sums, reference mappings, the additional tabulations above and scientific interpretation fall outside those four scalar claims.

The [paper](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/paper/latex/main.pdf) reports the experiment in Section 2.2. Its [receipt](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/paper/latex/main.viper.json) binds nine scalar results across three experiments, including the four measurements linked here. The [results manifest](https://github.com/pvd232/bami/blob/9e78e652cd8f98a57e2c13505ec90d69c03f36d0/reports/consensus-recovery-2026-12-19/results.json) records the metric references and SHA-256 of the uncompressed canonical panel, `d9a571b99192213a9a035bae24ef83050fd843c079e9ed37488dd6b47ae74bf1`.
