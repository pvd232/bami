# BAMI restart separation

**Scientific acceptance contract** · [BAMI checklist](../checklists/portable-metrics.md) · [Entity resolution](entity-resolution.md) · [VIPER specification](https://github.com/pvd232/viper/blob/64fb754e3d57e0495da70c60dd9d85e2784227cf/contracts/portable-metrics.md)

## Responsibility

BAMI must reproduce every eligible restart comparison for the frozen panel from its original candidate rows. For each field, retain enough evidence to recover its ordered source occurrences and check its exact value under the linked portable specification. A correct number with a substituted binding fails verification.

VIPER owns the expression language, arithmetic, proofs, Python authoring and verification. Its [checklist](https://github.com/pvd232/viper/blob/64fb754e3d57e0495da70c60dd9d85e2784227cf/checklists/portable-metrics.md) tracks PM-01 through PM-08. The linked revision fixes the specification. The [existing BAMI pin](https://github.com/pvd232/bami/blob/ad46ba5c1d91aa5bb7ed53f2ceb1b1a39af73ee9/pyproject.toml#L13) establishes the cosine baseline. PM-09 will record the implementing library revision and checker digests separately.

## PM-05 · Candidate selection

Use the [pinned fit](https://github.com/pvd232/bami/blob/ad46ba5c1d91aa5bb7ed53f2ceb1b1a39af73ee9/src/bami/diagnostics/saved_fit.py) from run `01M9T4BSFRVMK5YZMV0935DDT6`, attempt 1, stage `fit_control_programs`, output `control_programs`. Freeze the 51 program pairs from the archived panel. For each pair $A,B$, enumerate each $r<s$ once among restarts where **both** programs occur. An absent program excludes that restart. A missing member of an eligible comparison invalidates the evidence.

For each of $A_r,B_r,A_s,B_s$, select all rows of `normalized_restart_programs` with the corresponding restart and `cluster_assignments` label. Average the stored vectors on the original ordered `gene_ids` axis. Keep the length of each mean. Renormalizing it changes the statistic. This follows the [within-restart grouping convention](https://github.com/pvd232/bami/blob/ad46ba5c1d91aa5bb7ed53f2ceb1b1a39af73ee9/src/bami/diagnostics/control_programs.py#L42-L58).

$$
\begin{aligned}
S &= (A_r^\top A_s + B_r^\top B_s)/2, \\
T &= (A_r^\top B_s + B_r^\top A_s)/2, \\
\Delta_{rs} &= S-T = (A_r-B_r)^\top(A_s-B_s)/2.
\end{aligned}
$$

Here $S$ scores the original assignment and $T$ scores the swapped assignment. A positive exact gap favors the original, a negative gap favors the swap and zero means a tie. VIPER may use the factored expression for a gap-only request. The full diagnostic must also expose all four dot products, $S$ and $T$. Compute each requested value from its exact expression. Never reconstruct the gap from rounded display fields.

## PM-09 · Saved-fit reproduction

Link each comparison to the retained program IDs, both restart numbers, all four candidate groups and the originating measurements. Retain all seven fields in order — `a_r_a_s`, `b_r_b_s`, `a_r_b_s`, `b_r_a_s`, `same`, `swapped` and `same_minus_swapped`. Classify the exact gap before rounding. Apply the pinned verification rule independently to every field.

### Reference and comparison rules

The BAMI workspace holds the CSVs in `results/restart-distributions/` and the fit in `results/01M9T4BSFRVMK5YZMV0935DDT6/stages/fit_control_programs/control_programs/`. CSV restart numbers are one-based. Match by ordered program IDs and restart numbers, then check all four candidate counts against the fit.

| Reference | SHA-256 |
|---|---|
| `control_programs.npz` | `04a3cd33a7e4d409ed10d66f0ad3925ede0381767a97bf8a5aea0205673b5acf` |
| `program-pairs.csv` | `717268ede0d32478bcbf42f3bf6c3cef1c7d7916089437eadf96f50ca7a08e65` |
| `restart-comparisons.csv` | `cc291effaa5663eefca141e048e9d1ce2a29dbf9021342136a36579850166e16` |

1. **Coverage.** Recover exactly 1,978 distinct comparisons. Match all 1,937 original wins and 41 reversals by key. For programs 13 and 15, restarts 5 and 6, the counts are 2, 2, 1, 1 in role order. The archived gap is $-0.0939125797097562$.
2. **Numerical correctness.** Compare all seven scalar fields per row with an independent exact reference rounded once. Require identical words across the reference, optimized and unoptimized execution, both hosts and fresh reload. Reject any changed word or undefined reason.
3. **Historical comparison.** The archived NumPy calculation rounded intermediate values. Report the count of changed words and maximum absolute difference per field, identify the worst row and explain discrepancies. Keep this comparison separate from exact portable acceptance.

The reference output is the restart comparison table. Statistical summaries, report composition, independent consensus recovery and unrestricted Python compilation remain separate work.
