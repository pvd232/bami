# CNMF-BIO — Independent Pulver phase correspondence

## Question

Do reproducible, well-separated cNMF programs also recover gene identities associated with experimentally measured cell-cycle phases? This comparison tests biological correspondence independently of the internal cosine geometry. It is development evidence: the consulted reference is not an untouched confirmation dataset.

## Inputs and provenance

- Producing run: `01MA8W9QWEVRRYKJFPKXS6ZAAD`, stage `grade_pulver`, artifact `phase_scores`, SHA-256 `e15f5518682d0969b27a2461bc61fe6fe33dce8754a56ea3148e2650f1ae85c8`, 1,713,380 bytes, source revision `7948d0b8239d89941bb48817a03310d6b03f1b50`.
- Reference: Pulver et al. (2025), [DOI 10.1016/j.xgen.2025.100923](https://doi.org/10.1016/j.xgen.2025.100923). Reference construction run `01MA72YCZN6V2CNRS3D94BF8WD`, artifact `pulver_rhythmicity`, and publisher download `01MA6ZK7V5QJPV6AQG3YG7HPPH`.
- Program inputs: the eight [CNMF-02 representation score runs](../cnmf_representation/JOURNAL.md), their consensus artifacts, and frozen ordered 2,000-gene discovery panel. Exactly 1,847 common genes are used across the Pulver program-bank comparisons.
- [Evidence index](evidence.jsonl): original run and output identity, exact observed matching means and metric occurrences. The original 32 matching-mean records (eight arms × two density policies × two coverage populations) reported certified status. The audit authenticated saved result bytes and checked the metric references. The recorded mean certifies the reduction of supplied rank effects; matching optimality requires its own verification.
- Implementation: [frozen diagnostic](https://github.com/pvd232/bami/blob/7948d0b8239d89941bb48817a03310d6b03f1b50/src/bami/diagnostics/cnmf_biological_validation.py) and [experiment plan](https://github.com/pvd232/bami/blob/7948d0b8239d89941bb48817a03310d6b03f1b50/experiments/cnmf_biological_validation/PLAN.md).

## Methods

Let $K$ be the count of programs in one eligible population, $G=1847$ the number of shared genes, and $T=8$ the number of reference phases. The program weight matrix is $H\in\mathbb R^{K\times G}$, with row index $k\in[K]$, gene index $g\in[G]$, and $[n]=\{1,\ldots,n\}$. For reference phase $t\in[T]$, let $A_t\subseteq[G]$ contain rhythmic genes assigned to phase $t$, and $B_t=[G]\setminus A_t$ contain all other shared genes. The background is fixed across the original eight banks.

### Gene ranking and one-to-one matching

The tie-aware rank-biserial effect for a program–phase pair is
$$
E_{kt}=\frac{\sum_{a\in A_t}\sum_{b\in B_t}\operatorname{sgn}(H_{ka}-H_{kb})}{|A_t||B_t|}.
$$
Here $\operatorname{sgn}$ returns +1 for a larger phase-gene weight, 0 for equal weights and −1 for a smaller weight. The effect ranges from −1 to +1. If phase genes win seven of nine comparisons and lose two, the effect is $5/9\approx0.556$. A higher effect means preferential weighting of phase-associated genes, not a probability of correctly predicting a cell's phase.

Let $\mathcal M$ be the set of one-to-one partial matchings between $[K]$ and $[T]$. Define
$$
S(H)=\frac1T\max_{M\in\mathcal M}\sum_{(k,t)\in M}\max(0,E_{kt}).
$$
Unmatched phases receive zero credit; each program can claim at most one phase. The reference denominator is always eight. The stored observed matching-mean reduction uses $\texttt{Bami.Metrics.Recovery.average}$.

### Geometry-preserving negative control

Let $P_r$ be a permutation matrix on the shared gene coordinates for replicate $r\in[R]$, with $R=1000$. The same permutation applies to every program:
$$
(H P_r)(H P_r)^\top=H P_rP_r^\top H^\top=HH^\top.
$$
Norms, sparsity, Euclidean distances and pairwise cosine values are preserved, even though the reference gene labels remain fixed and the program weights are assigned to different genes. Within-stratum permutations further preserve coarse expression prevalence and normalized-expression variance. The discovery-training characteristics are rank-binned into four bins each (up to 16 joint strata).

For the saved binary64 null scores $s_r=S(HP_r)$, define
$$
\overline s=\frac{1}{R}\sum_{r=1}^R s_r,\qquad
\Delta=S(H)-\overline s,\qquad
p_{\mathrm{MC}}=\frac{1+\sum_{r=1}^R\mathbf 1[s_r\geq S(H)]}{R+1}.
$$
The matched-null baseline accounts for positive chance correspondence introduced by the matching. The null preserves geometry; it does not establish freedom from all biological confounding.

### Significance counts

Apply a one-sided Mann–Whitney U test for each program–phase pair, with Benjamini–Hochberg adjustment over the within-bank family. Define $Q_{kt}=\mathbf 1[q_{kt}<0.05]$.
$$
N_{\mathrm{programs}}=\sum_{k=1}^K\mathbf 1\!\left[\sum_{t=1}^T Q_{kt}>0\right],\qquad
N_{\mathrm{phases}}=\sum_{t=1}^T\mathbf 1\!\left[\sum_{k=1}^K Q_{kt}>0\right].
$$
These count different objects; multiple programs may correspond to the same phase. The significance counts and original p-values are descriptive numerical output. Correlated genes limit nominal inference.

## Results — eight untreated expression representations

Primary density policy, covered programs. The observed mean has its existing certified metric result. The null and significance summaries use the SHA-256-verified original artifact; the exact null arithmetic was independently replayed as described below.

| Arm | Observed Pulver ↑ | Matched null mean | Excess above null ↑ | Significant programs | Phases recovered |
|---|---:|---:|---:|---:|---:|
| 000 | 0.237414 | 0.065212 | 0.172202 | 7/20 | 5/8 |
| 001 | 0.352886 | 0.089902 | 0.262984 | 11/20 | 6/8 |
| 010 | 0.271346 | 0.062506 | 0.208840 | 9/18 | 6/8 |
| 011 | 0.312531 | 0.071967 | 0.240563 | 11/21 | 6/8 |
| 100 | 0.235199 | 0.068595 | 0.166604 | 6/21 | 5/8 |
| 101 | 0.333922 | 0.088874 | 0.245048 | 10/23 | 6/8 |
| 110 | 0.217604 | 0.062566 | 0.155037 | 9/17 | 6/8 |
| 111 | 0.323108 | 0.074149 | 0.248959 | 11/21 | 6/8 |

Each displayed arm exceeds all 1,000 matched null scores and all 1,000 unrestricted null scores, yielding $p_{\mathrm{MC}}=1/1001$ for both null populations. This is a Monte Carlo tail fraction conditional on the chosen bank, reference and permutation scheme.

### Independent arithmetic replay

The [null replay](null_replay.json) covers all 64 saved arrays: 32 observed populations × two null designs, each with 1,000 scores. The [Lean replay source](NullReplay.lean) converts the stored binary64 scores and observed score to exact rational values using a shared integer denominator from the archived bits, computes the sum, exact mean, excess and plus-one tail under the existing $\texttt{Recovery.average}$ and $\texttt{PopulationRate.rate}$ definitions, and independently agrees with Python exact arithmetic for all 64. The replay input/output and source hashes are recorded. This verifies the reduction of the stored numerical arrays, rather than the original generation of the permutations, the rank comparisons, the optimality of each assignment, or new VIPER MetricResult occurrences. It avoids regenerating the permutations. The significance counts remain numerical summaries.

### Interpretation

The paired SD-scaling contrasts in observed biological correspondence are +0.115472 (000→001), +0.041185 (010→011), +0.098723 (100→101), and +0.105504 (110→111). All four comparisons improve phase correspondence, with the independently replayed factorial mean effect of approximately +0.0902. Arm 100's high internal consistency/separation (0.8845/0.7602) coexists with a weaker observed Pulver score of 0.235199 than arm 001 (0.352886), despite arm 001's lower separation (0.5487). The geometry-preserving null further demonstrates why the internal cosine endpoints alone cannot establish particular gene identities.

The CNMF-03 follow-ups must use the same gene background and explicit signed-channel projection before ranking their Pulver correspondence. The published original run does not contain those adjusted banks; earlier in-memory linear-double scores must not be reported as certified occurrences. Consult the [CNMF-03 journal](../cnmf_nuisance/JOURNAL.md) for the recovered Dixit and fidelity comparisons and the outstanding diagnostics.
