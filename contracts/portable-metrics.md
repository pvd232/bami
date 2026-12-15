# Portable metric expressions in VIPER

**Scope** · Nine planned steps, starting with Lean. [Implementation checklist](../checklists/portable-metrics.md) · [Existing entity resolution contract](entity-resolution.md)

## Guarantee

For the same versioned expression, authenticated inputs and numerical policy, every supported execution environment must produce **identical binary64 bits for each requested scalar or the same declared undefined reason**. VIPER must reject an incorrect answer even when two independent workers agree on it.

A metric author composes typed operations. VIPER defines their mathematical meaning. Lean verifies the transformations and the numerical acceptance rule. BAMI supplies the first application, restart separation. A new formula composed entirely of supported operations must run through the same verifier without a new metric-specific branch or proof.

## Meaning of a portable result

Let $e$ be the frozen typed expression, $x$ the ordered inputs including their axes and multiplicities, $p$ the output policy, and $o$ a proposed encoded outcome. Admission requires a supported expression, valid bindings and outputs within the declared domain and encoding range. For every admitted request, Lean must establish the following equivalence.

$$
\operatorname{accept}(e,x,p,o) \iff o = \operatorname{encode}_p(\operatorname{eval}(e,x)).
$$

Prove existence and uniqueness of the encoded outcome. Uniqueness implies parity between any two accepted executions. Each supported backend must also return the required result on admitted requests. A crash, timeout, unsupported operation or rejected claim counts as an execution failure. Two failures cannot establish portability.

### Expression and arithmetic

- **PM-01** · Begin with vector inputs identified by role, vector subtraction, dot product, scalar addition and subtraction, and multiplication by a rational constant. Each vector has an ordered axis. Require compatible axes even when lengths match. Keep application names and program IDs outside the language.
- **PM-02** · Interpret finite binary32 input words exactly as rationals. Evaluate the expression without intermediate rounding. Coordinate operations cover the entire shared axis. Reject malformed inputs and invalid bindings before evaluation.
- **PM-03** · Define the mathematical meaning of each operation independently of the execution algorithm. Prove by structural induction that the executable evaluator agrees with that meaning for every well-typed expression. Extend the proof with each new constructor. Include a second formula, squared distance, to exercise the same primitives independently of BAMI.
- **PM-04** · For every enabled rewrite, prove that evaluation preserves every requested output. The optimizer may change the execution plan while the original expression and requested field identities remain available for verification.
- **PM-05** · Add the componentwise arithmetic mean over a nonempty collection of aligned vectors. Retain the source occurrence of each member. Equal-valued candidates at different positions each count once. Reject missing, duplicated or substituted occurrences against the expected selection.
- **PM-06** · Round each requested exact scalar once to nearest binary64, ties to even. Encode exact zero as positive zero and preserve the sign when a nonzero value rounds to zero. Support subnormals. Reject nonfinite inputs and binary64 overflow in this first profile. Allow undefined outcomes only for declared, input-derived reasons.

### Authoring and execution

- **PM-07** · Capture a typed expression from the supported Python operations. Freeze the language version, ordered roles, constants, operation tree, requested outputs and numerical policy. Reject unsupported Python behavior during authoring. A function name, type signature or sample output alone cannot establish its formula.
- **PM-08** · Bind the expression and source interpretation to the trusted plan. Each worker independently resolves the authorized inputs. Verify roles, keys, source positions, multiplicities, owner and execution IDs before comparing values. Check proposed outcomes against the source and frozen expression before publication and on independent reload. Retain the original measurement address for each field. Reuse requires the [proved acceptance criterion](../evidence/entity-resolution/reuse/production/MetricReuse.lean) and fresh occurrence checks.
- **PM-09** · Apply this path to the saved BAMI comparisons below. Preserve the existing portable cosine policy and the ability to read its records with their writing version. Keep the historical NumPy analysis separately identifiable.

The proof applies to the admitted values and decoded expression. Runtime checks must establish faithful Python extraction, byte encoding, source authentication and use of the pinned checker. The initial host comparison covers macOS arm64 and Linux x86-64. Each additional backend must demonstrate the same behavior before claiming support.

## BAMI acceptance case

Use the [pinned fit](https://github.com/pvd232/bami/blob/ad46ba5c1d91aa5bb7ed53f2ceb1b1a39af73ee9/src/bami/diagnostics/saved_fit.py) from run `01M9T4BSFRVMK5YZMV0935DDT6`, attempt 1, stage `fit_control_programs`, output `control_programs`. Freeze the 51 program pairs from the archived panel. For each pair $A,B$, enumerate each $r<s$ once among restarts where **both** programs occur. An absent program excludes that restart. A missing member of an eligible comparison invalidates the evidence.

For each of $A_r,B_r,A_s,B_s$, select all rows of `normalized_restart_programs` with the corresponding restart and `cluster_assignments` label. Average the stored vectors on the original ordered `gene_ids` axis. Keep the length of each mean. Renormalizing it changes the statistic. This follows the [within-restart grouping convention](https://github.com/pvd232/bami/blob/ad46ba5c1d91aa5bb7ed53f2ceb1b1a39af73ee9/src/bami/diagnostics/control_programs.py#L42-L58).

$$
\begin{aligned}
S &= (A_r^\top A_s + B_r^\top B_s)/2, \\
T &= (A_r^\top B_s + B_r^\top A_s)/2, \\
\Delta_{rs} &= S-T = (A_r-B_r)^\top(A_s-B_s)/2.
\end{aligned}
$$

Here $S$ scores the original assignment and $T$ scores the swapped assignment. A positive exact gap favors the original, a negative gap favors the swap and zero means a tie. The final equality is the first optimization to prove. A gap-only request may use one dot product. The full diagnostic must also expose all four dot products, $S$ and $T$. Compute each requested value from its exact expression. Never reconstruct the gap from rounded display fields.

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
