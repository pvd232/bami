# CNMF-01 — External Dixit gene-state grade

19 December 2026. Exploratory comparison of all eight density × coverage arms against independently reconstructed wild-type K562 state signatures. [Frozen consensus fits](../cnmf_filter_consensus/JOURNAL.md) · [Internal cosine comparisons](../cnmf_filter_scores/JOURNAL.md).

## Provenance

User-supplied external references: download `01MA7ABV14AD01BTJ1HYCMBZ3Z`, 11-state reconstruction `01MA7AFZMWRN2XCRRJFTGAY93B`, 17-state reconstruction `01MA7AD38XZQHRKPRT6W1XTSP1`, primary existing comparison `01MA7AJWQ7T2C5JEX699X6666M`, sensitivity comparison `01MA7ANCKVHG2GK6V2BJX2A55V`. Use the reconstruction's signed gene-level mean z-score differences as the primary reference and Welch-t values as sensitivity. These are newly reconstructed state identities, rather than the original nine published Dixit states. Both reference resolutions originate from the same external population.

The initial grade retrieved all four exact consensus artifacts and two reference signature artifacts directly through VIPER's immutable cloud URIs, after bypassing the fresh VM's missing local catalog. Their hashes, reference identities and full matching results are preserved in [exploratory_summary.json](exploratory_summary.json). The initial calculation used native SciPy average ranks, NumPy binary64 normalized centered-rank products and SciPy maximum-weight assignment. The input retrieval was verified; its numerical grade was exploratory and issued no VIPER metric result. An annotated exact-bound replay is supplied in [the diagnostic](../../src/bami/diagnostics/cnmf_dixit_grade.py) and [launcher](../../scripts/cnmf_dixit_grade.py). Its execution is pending.

## Method and decision

Align unique Ensembl IDs after removing version suffixes. Restrict all arms to the same 1,841 shared genes. For program a and reference state s, let rho(a,s) be the Spearman correlation of the fixed program weights and signed state-vs-rest gene effects using average tied ranks. Use positive correspondence w(a,s)=max(0,rho(a,s)); negative correspondence receives zero credit.

Primary bank grade: maximize sum of w over a one-to-one partial matching M, then divide by the number of reference states. This gives unmatched reference states zero credit and prevents multiple BAMI programs from independently claiming the same state. Secondary summaries: mean over reference states of their best positive program correlation; mean over programs of their best positive state correlation; and the symmetric matching score dividing by max(program count, reference state count). Extra BAMI programs can be legitimate non-Dixit biology, so the symmetric score is descriptive rather than a selection rule. Report all populations separately.

## Exploratory results

| Reference | Density | Coverage | Programs | One-to-one mean | Best per reference | Best per program | Welch-t one-to-one |
|---|---|---|---:|---:|---:|---:|---:|
| 11-state | unfiltered | all | 30 | 0.258198 | 0.263137 | 0.223357 | 0.265236 |
| 11-state | unfiltered | covered | 25 | 0.255349 | 0.263137 | 0.224087 | 0.260652 |
| 11-state | primary | all | 30 | 0.260072 | 0.268516 | 0.217863 | 0.266518 |
| 11-state | primary | covered | 23 | 0.258024 | 0.266510 | 0.224909 | 0.264332 |
| 11-state | aggressive | all | 30 | 0.265220 | 0.269979 | 0.222466 | 0.269342 |
| 11-state | aggressive | covered | 20 | 0.253681 | 0.264171 | 0.224857 | 0.256157 |
| 11-state | conservative | all | 30 | 0.249826 | 0.255012 | 0.220624 | 0.257680 |
| 11-state | conservative | covered | 26 | 0.249826 | 0.255012 | 0.217851 | 0.256096 |
| 17-state | unfiltered | all | 30 | 0.246762 | 0.257044 | 0.233116 | 0.256126 |
| 17-state | unfiltered | covered | 25 | 0.236021 | 0.255184 | 0.232081 | 0.243063 |
| 17-state | primary | all | 30 | 0.247412 | 0.258508 | 0.233233 | 0.253942 |
| 17-state | primary | covered | 23 | 0.234064 | 0.257129 | 0.239983 | 0.240593 |
| 17-state | aggressive | all | 30 | 0.239628 | 0.259057 | 0.233890 | 0.246539 |
| 17-state | aggressive | covered | 20 | 0.215760 | 0.253875 | 0.234807 | 0.222018 |
| 17-state | conservative | all | 30 | 0.237931 | 0.247735 | 0.235948 | 0.248333 |
| 17-state | conservative | covered | 26 | 0.232508 | 0.247735 | 0.234592 | 0.240428 |

Under the coverage rule, the primary 0.7214 cutoff preserves external correspondence: the 11-state one-to-one mean increases from 0.255349 to 0.258024, while the 17-state mean decreases slightly from 0.236021 to 0.234064. Aggressive filtering has substantially larger internal cosine separation but lowers the 17-state one-to-one mean to 0.215760, 8.58% below the unfiltered covered reference. The independent external state scores therefore favor carrying primary and unfiltered as provisional finalists. Aggressive remains a sensitivity arm; do not optimize thresholds on these observed reference correlations. Full split-restart recovery and downstream prediction remain necessary before interpreting biological quality. The two state resolutions are sensitivity comparisons from one study, rather than independent replications.
