# CNMF-02 — Expression representation factorial

## Question and hypothesis

Which expression representation produces reproducible, distinguishable, and biologically informative transcriptional programs for non-targeting K562 controls? Each representation changes the reconstruction loss that NMF optimizes. Library normalization controls for total expression across cells, log1p compresses high expression, and inverse-variance weighting can increase the contribution of weaker coordinated programs. The experiment measures the individual and interacting effects of these transformations.

## Inputs and provenance

- Raw atlas: pinned Figshare file 35773219, 10,661,879,995 bytes, SHA-256 `3e5a63a9e892b21029bb55fca4e12517a49aad7af6c14133ca63d12cf68c6cee`. Historical run `01M9RS7EBNXHJSX25YY7920C0Z` failed. Recover the byte-identical object from `gs://bami-viper-495543090294/viper/pvd232/bami_fresh_20261214/blobs/3e5a63a9e892b21029bb55fca4e12517a49aad7af6c14133ca63d12cf68c6cee#1797614573359966`. Declare `inputs/cnmf02-atlas.h5ad` as a VIPER external input. Preparation verifies the byte count and digest before opening the atlas; the recovered content has an external-input identity.
- Gene exclusions: [control gene exclusions](../../config/control_gene_exclusions.json) and [immediate early genes](../../config/immediate_early_genes.json).
- Shared preparation: [01MA7P03RK5FPE1M9Z4K2KJFGT](../prepare_cnmf_expression_01ma7p03rk5fpe1m9z4k2kjfgt/runs/baseline/01MA7P03RK5FPE1M9Z4K2KJFGT/resolved.yaml), stage `prepare_cnmf_expression`, outputs `train`, `development`, `confirmation`, and `manifest`.
- Independent Dixit reference reconstructions: 11-state run `01MA7AFZMWRN2XCRRJFTGAY93B` and 17-state run `01MA7AD38XZQHRKPRT6W1XTSP1`.

## Methods

### Shared data and expression transformations

Assign disjoint cells by SHA-256 ordering of unique cell IDs and seed 9, with 80% training, 10% development, and 10% confirmation. Estimate five-MAD QC bounds among training controls and select 2,000 Seurat v3 variable genes among QC-passing training controls, applying the biological exclusion lists. Hold the ordered gene panel fixed across arms. Cell-level partitions provide disjoint cells; independent biological replication requires separate sampling units.

Let $n$ be the number of training cells, $p=2000$ the number of selected genes, $C_{ij}\geq0$ the raw count for cell $i\in\{1,\ldots,n\}$ and gene $j\in\{1,\ldots,p\}$, and $L_i>0$ the cell's full-atlas library size before panel restriction. Factors $l,g,s\in\{0,1\}$ toggle library normalization, log1p, and variance scaling, respectively. Apply them in that order:

$$
\begin{aligned}
B_{ij}(l)&=\begin{cases}
C_{ij}&l=0,\\
10^4 C_{ij}/L_i&l=1,
\end{cases}\\
Y_{ij}(l,g)&=\begin{cases}
B_{ij}(l)&g=0,\\
\ln(1+B_{ij}(l))&g=1,
\end{cases}\\
\overline{Y}_j&=\frac{1}{n}\sum_{i=1}^nY_{ij},\\
\sigma_j^2&=\frac{1}{n}\sum_{i=1}^n(Y_{ij}-\overline{Y}_j)^2,\\
X_{ij}(l,g,s)&=\begin{cases}
Y_{ij}(l,g)&s=0,\\
Y_{ij}(l,g)/\sigma_j&s=1.
\end{cases}
\end{aligned}
$$

The population standard deviation $\sigma_j$ uses training cells only, binary64 accumulation, and a binary32 divisor for scaling. Scaling leaves the gene mean at $\overline{Y}_j/\sigma_j$; centering stays disabled. Invalid training standard deviations fail explicitly, preserving the common panel. The [expression preparation and transformation](../../src/bami/data/cnmf_representation.py) implement these operations in the declared order.

The following values illustrate the effect of each operation; they are hypothetical counts and errors.

| Transformation | Example | Effect |
|---|---|---|
| Library normalization | Two cells each contain 100 counts of gene A. Their library sizes are 1,000 and 10,000; normalization produces 1,000 and 100. | NMF sees relative gene abundance. |
| Log1p | Values 0, 9, and 99 become 0, 2.30, and 4.61. | A tenfold increase in the shifted count becomes an additive increase of approximately 2.30. High expression is compressed. |
| Variance scaling | Genes A and B have SDs of 8 and 2. A four-unit reconstruction residual becomes 0.5 and 2 after scaling; squared errors are 0.25 and 4. | The lower-variance gene has sixteen times the loss weight for the same original error. |

### Eight-arm factorial design

Each arm identifier has three digits in the order library normalization, log1p, variance scaling. A 1 enables that operation.

| Arm | Library normalization | Log1p | Variance scaling | VIPER fit run |
|---|---|---|---|---|
| 000 | — | — | — | [01MA7PN87DXJFVM904TRXTNVPS](../cnmf02_l0g0s0/runs/l0g0s0/01MA7PN87DXJFVM904TRXTNVPS/resolved.yaml) |
| 001 | — | — | Yes | [01MA7R9AP63QY2NRWS7BN83AXB](../cnmf02_l0g0s1/runs/l0g0s1/01MA7R9AP63QY2NRWS7BN83AXB/resolved.yaml) |
| 010 | — | Yes | — | [01MA7RKD4NN4HYB0S33AFA7AHF](../cnmf02_l0g1s0/runs/l0g1s0/01MA7RKD4NN4HYB0S33AFA7AHF/resolved.yaml) |
| 011 | — | Yes | Yes | [01MA7RRB6CMFQWB1Y20HZJCDPS](../cnmf02_l0g1s1/runs/l0g1s1/01MA7RRB6CMFQWB1Y20HZJCDPS/resolved.yaml) |
| 100 | Yes | — | — | [01MA7RZXCN0E2A3RT2VNK89KQK](../cnmf02_l1g0s0/runs/l1g0s0/01MA7RZXCN0E2A3RT2VNK89KQK/resolved.yaml) |
| 101 | Yes | — | Yes | [01MA7S7X3TNGKFYCSGD18ZR8EJ](../cnmf02_l1g0s1/runs/l1g0s1/01MA7S7X3TNGKFYCSGD18ZR8EJ/resolved.yaml) |
| 110 | Yes | Yes | — | [01MA7SGGKW9WKM5Q1V9X9P96XT](../cnmf02_l1g1s0/runs/l1g1s0/01MA7SGGKW9WKM5Q1V9X9P96XT/resolved.yaml) |
| 111 | Yes | Yes | Yes | [01MA7SSFBHX5ZT2NBRXNKSXDTT](../cnmf02_l1g1s1/runs/l1g1s1/01MA7SSFBHX5ZT2NBRXNKSXDTT/resolved.yaml) |

Comparing 000 with 100 isolates library normalization. Comparing 100 with 110 isolates log1p under library normalization. Comparing the 000 → 010 difference with the 100 → 110 difference tests whether library normalization changes the effect of log1p. Arm 001 is the count-variance reference; arm 110 is normalized-log expression before nuisance regression.

### NMF objective and fit diagnostics

For each arm, use the same CUDA initial RNG identity, $R=12$ restarts, $K=30$ programs per restart, 500 maximum updates, unchanged solver bounds, and zero program and cell-weight penalties. Nuisance regression is disabled. With $X\in\mathbb{R}_{\geq0}^{n\times p}$, restart $r\in\{0,\ldots,R-1\}$ fits nonnegative cell usages $W_r\in\mathbb{R}_{\geq0}^{n\times K}$ and gene programs $H_r\in\mathbb{R}_{\geq0}^{K\times p}$ with the existing bounded solver:

$$
J_r(W_r,H_r)=\frac12\|X-W_rH_r\|_F^2.
$$

For a variance-scaled arm, let $D=\mathrm{diag}(\sigma_1,\ldots,\sigma_p)$, so $X=YD^{-1}$. Express the fitted reconstruction in the original transformed-expression coordinates as $\widehat{Y}=W_rH_rD$. The loss becomes

$$
\begin{aligned}
\|X-W_rH_r\|_F^2
&=\|(Y-\widehat{Y})D^{-1}\|_F^2\\
&=\sum_{i=1}^{n}\sum_{j=1}^{p}
\frac{(Y_{ij}-\widehat{Y}_{ij})^2}{\sigma_j^2}.
\end{aligned}
$$

Variance scaling therefore assigns gene $j$ loss weight $1/\sigma_j^2$. The sixteen-fold weighting in the worked example follows from $(8/2)^2$.

Measure the native-scale error per restart by

$$
\mathrm{RMSE}_r=\sqrt{\frac{1}{np}
\sum_{i=1}^{n}\sum_{j=1}^{p}
(X_{ij}-(W_rH_r)_{ij})^2}.
$$

Its equal-restart mean is $R^{-1}\sum_r\mathrm{RMSE}_r$. Record the actual updates and the numbers of factor entries at the configured lower and upper bounds. For a factor tensor $F$ with $N_F$ scalar entries, lower bound $\epsilon$, and upper bound $u$, the corresponding saturation fractions are

$$
q_{\mathrm{lower}}(F)=\frac{1}{N_F}\sum_{v\in F}\mathbf{1}[v\leq\epsilon],
\qquad
q_{\mathrm{upper}}(F)=\frac{1}{N_F}\sum_{v\in F}\mathbf{1}[v\geq u].
$$

Here $v$ ranges over scalar entries and $\mathbf{1}$ denotes an indicator. These diagnostics expose differences in numerical scale and convergence. Native-scale RMSE compares fits within a representation; cross-representation fidelity requires a shared target.

Each arm produces $RK=360$ candidates, for 96 joint NMF restarts and 2,880 candidate vectors across eight arms. Preserve the original program weights, L2-normalized binary32 candidates, cell/gene identities, training SD, RNG digest, restart RMSE, updates, and saturation counts. The [fit implementation](../../src/bami/data/cnmf_representation.py) reuses its disposable CUDA buffer; the [existing solver](../../src/bami/data/control_programs.py) computes direct residual RMSE.

## Evaluation metrics and their interpretation

### 1. Candidate retention and distinct-restart coverage

Let $I$ be the candidate occurrence inventory of size $RK$, $v_t\in\mathbb{R}^{p}$ the stored L2-normalized binary32 vector for occurrence $t\in I$, and $N_L(t)$ its $L=\max(1,\lfloor0.3R\rfloor)$ nearest different occurrences by Euclidean distance. Resolve equal distances by stable occurrence ID. Its density score and density-survival fraction at cutoff $\tau$ are

$$
d_t=\frac{1}{L}\sum_{u\in N_L(t)}\|v_t-v_u\|_2,
\qquad
f_{\mathrm{density}}=\frac{1}{RK}\sum_{t\in I}\mathbf{1}[d_t<\tau].
$$

Smaller scores identify candidates in denser neighborhoods. Compare the unfiltered inventory with the primary frozen threshold $\tau=0.7214$ carried forward from CNMF-01. Fit exact GPU Lloyd K-means with $K=30$ and select the minimum-inertia result from ten independently checked initializations.

Let $G_{ar}$ denote retained candidate occurrences assigned to cluster $a\in\{0,\ldots,K-1\}$ from restart $r$. Compute coverage by unique restart membership, even when a restart contributes multiple candidates:

$$
c_a=\sum_{r=0}^{R-1}\mathbf{1}[|G_{ar}|>0],
\qquad
\gamma_a=\frac{c_a}{R}.
$$

Compare the all-cluster set with the covered set $A_{70}=\{a:10c_a\geq7R\}$. For either selected cluster population $A$, report count $|A|$, fraction $|A|/K$, and mean coverage $|A|^{-1}\sum_{a\in A}\gamma_a$. At $R=12$, coverage requires at least nine distinct restarts. Ten candidates from two restarts yield only $2/12$ coverage.

### 2. Within-cluster consistency and between-cluster separation

Define true cosine for two nonzero candidate vectors:

$$
\mathrm{cos}(v_t,v_u)=\frac{v_t^\top v_u}{\|v_t\|_2\|v_u\|_2}.
$$

Use the stored norms in the denominator, since rounded binary32 normalized vectors can differ from unit length. For nonempty groups from two distinct restarts, define the Cartesian mean similarity

$$
S_{ab}^{rs}=\frac{1}{|G_{ar}||G_{bs}|}
\sum_{t\in G_{ar}}\sum_{u\in G_{bs}}\mathrm{cos}(v_t,v_u),
\qquad r<s.
$$

For each cluster $a$, let $P_a=\{(r,s):r<s,\ |G_{ar}|>0,\ |G_{as}|>0\}$. Mean consistency weights valid restart pairs equally within each cluster and then weights clusters equally in population $A$:

$$
C_a=\frac{1}{|P_a|}\sum_{(r,s)\in P_a}S_{aa}^{rs},
\qquad
\overline{C}_A=\frac{1}{|A|}\sum_{a\in A}C_a.
$$

High consistency means that the cluster recurs with similar gene weights across restarts. Separation also penalizes resemblance to another cluster. For two distinct clusters $a<b$ and two restarts $r<s$, require all four groups $G_{ar},G_{as},G_{br},G_{bs}$ to be nonempty. The within-identity and swapped-identity scores yield

$$
\begin{aligned}
\Delta_{abrs}
&=\frac{S_{aa}^{rs}+S_{bb}^{rs}}{2}
-\frac{S_{ab}^{rs}+S_{ba}^{rs}}{2}\\
&=\frac{S_{aa}^{rs}+S_{bb}^{rs}-S_{ab}^{rs}-S_{ba}^{rs}}{2}.
\end{aligned}
$$

For example, same-identity similarities 0.90 and 0.80, and swapped similarities 0.40 and 0.30, give separation $0.85-0.35=0.50$. A positive gap means the two cluster identities are more consistent than their swapped counterparts across that restart pair.

Let $\mathcal{E}_A$ contain every eligible $(a,b,r,s)$ with both clusters in $A$. The primary descriptive metric and positive-gap fraction are

$$
\overline{\Delta}_A=\frac{1}{|\mathcal{E}_A|}
\sum_{(a,b,r,s)\in\mathcal{E}_A}\Delta_{abrs},
\qquad
p_+=\frac{\sum_{e\in\mathcal{E}_A}\mathbf{1}[\Delta_e>0]}{|\mathcal{E}_A|}.
$$

Here $e$ denotes one eligible tuple and $\Delta_e$ its separation. Report the eligible count, positive, negative and exact-zero tie counts. For a certified gap enclosure $[\Delta^-,\Delta^+]$, positivity requires $\Delta^->0$, negativity requires $\Delta^+<0$, and a tie requires both endpoints equal zero. An enclosure with unresolved sign requires refinement or an explicit unresolved outcome; the current sign checker raises on ambiguity. Empty required populations are undefined. Different eligible populations produce different arm-specific estimands.

The [restart similarity calculation](../../src/bami/diagnostics/restart_similarity.py) and [independent representation-score Lean replay](../../lean/CnmfRepresentationScores.lean) define the group means, exact cosine enclosures, and complete eligible inventories.

### 3. Split-half program recovery

Split the twelve restarts into two disjoint groups of six using the frozen complementary-partition inventory. Evaluate the same 32 predeclared partitions for development; reserve all 462 complementary partitions for finalists. Recompute density and clustering inside each half with its own candidates and the frozen cutoff. Covered clusters require at least five distinct restarts per half.

Let $U$ and $V$ be the two nonempty retained-center sets and $M$ a one-to-one matching between them. Choose the matching maximizing total true cosine:

$$
M^*=\underset{M}{\mathrm{arg\,max}}
\sum_{(u,v)\in M}\mathrm{cos}(u,v).
$$

Calculate both the recovery score and the matched-only mean:

$$
\mathrm{Recovery}(U,V)=\frac{\sum_{(u,v)\in M^*}\mathrm{cos}(u,v)}
{\max(|U|,|V|)},
\qquad
\mathrm{MatchedMean}(U,V)=\frac{\sum_{(u,v)\in M^*}\mathrm{cos}(u,v)}
{|M^*|}.
$$

A three-center bank matched to a two-center bank with similarities 0.9 and 0.8 gives matched mean 0.85 and recovery $1.7/3\approx0.567$. The larger denominator gives the unmatched center zero credit. Report the matching, counts, and unmatched centers. Average the scores with equal split weight over the complete frozen screen and report its actual size. Overlapping partitions are descriptive restart-stability measurements, with separate biological replication required for confirmation. The [split-recovery implementation](../../src/bami/diagnostics/cnmf_split_recovery.py) and [journal](../cnmf_split_recovery_screen/JOURNAL.md) specify the partition and matching checks.

### 4. Biological correspondence with Dixit reference states

Align unique Ensembl identifiers across the shared gene panel and each external state reconstruction; record the actual common gene count. Let $q$ be that count, $h_a\in\mathbb{R}^q$ the aligned consensus program, and $z_b\in\mathbb{R}^q$ the aligned signed state-vs-rest effect for reference state $b$. Evaluate the primary mean-z-difference signature and Welch-t sensitivity separately.

Let $\mathcal{R}_j(x)$ be the average tied rank of coordinate $j$ in a vector $x$. Center both rank vectors by their mean rank $(q+1)/2$. Spearman correlation is the cosine of those centered ranks:

$$
\begin{aligned}
\widetilde{h}_{aj}&=\mathcal{R}_j(h_a)-(q+1)/2,\\
\widetilde{z}_{bj}&=\mathcal{R}_j(z_b)-(q+1)/2,\\
\rho_{ab}&=\frac{\sum_{j=1}^{q}\widetilde{h}_{aj}\widetilde{z}_{bj}}
{\sqrt{\sum_j\widetilde{h}_{aj}^2}\sqrt{\sum_j\widetilde{z}_{bj}^2}},\\
w_{ab}&=\max(0,\rho_{ab}).
\end{aligned}
$$

Undefined constant-rank vectors fail explicitly. Negative correspondence receives zero credit. Let $A$ be the selected program population and $B$ the reference state population. Choose a maximum-total-weight one-to-one matching $M_D$ in the $w_{ab}$ matrix. The primary reference grade and secondary summaries are

$$
\begin{aligned}
Q_{\mathrm{reference}}&=\frac{\sum_{(a,b)\in M_D}w_{ab}}{|B|},\\
Q_{\mathrm{refbest}}&=\frac{1}{|B|}\sum_{b\in B}\max_{a\in A}w_{ab},\\
Q_{\mathrm{progbest}}&=\frac{1}{|A|}\sum_{a\in A}\max_{b\in B}w_{ab},\\
Q_{\mathrm{symmetric}}&=\frac{\sum_{(a,b)\in M_D}w_{ab}}{\max(|A|,|B|)}.
\end{aligned}
$$

The primary grade rewards distinct recovery of external reference states and gives unmatched states zero credit. Best-per-state may reward several reference states matching the same program. Best-per-program measures external correspondence of the learned bank. Symmetric matching also penalizes extra learned programs, which may represent biology absent from the reference; treat that score descriptively. Use both the 11-state and 17-state references as sensitivity resolutions of the same external population. The [Dixit numerical grade](../../src/bami/diagnostics/cnmf_dixit_grade.py) and [external-grade journal](../cnmf_filter_reference_grade/JOURNAL.md) establish these score definitions.

### 5. Held-out common-target expression fidelity (planned)

Compare each representation against the same normalized-log expression target. Use training-fitted programs and infer nonnegative usage for development cells while holding the program bank fixed. Let $m$ be the number of selected programs, $n_d$ the development cell count, $U_{tr}\in\mathbb{R}^{n\times m}$ and $U_d\in\mathbb{R}^{n_d\times m}$ the inferred training and development usages, and $T_{tr}\in\mathbb{R}^{n\times p}$ and $T_d\in\mathbb{R}^{n_d\times p}$ their shared normalized-log targets.

The planned ridge decoder fits a matrix $\Theta\in\mathbb{R}^{m\times p}$ using training observations. For an unpenalized intercept row $b\in\mathbb{R}^{1\times p}$, one explicit formulation is

$$
(\widehat{\Theta},\widehat{b})=
\underset{\Theta,b}{\mathrm{arg\,min}}
\left(\|T_{tr}-U_{tr}\Theta-\mathbf{1}_n b\|_F^2
+\lambda\|\Theta\|_F^2\right),
$$

where $\lambda>0$ is a common prespecified ridge coefficient and $\mathbf{1}_n$ is a column of $n$ ones. Freeze the decoder's intercept and penalty conventions before evaluation. The held-out target-scale error is

$$
\widehat{T}_d=U_d\widehat{\Theta}+\mathbf{1}_{n_d}\widehat b,
\qquad
\mathrm{RMSE}_{\mathrm{dev}}=\frac{\|T_d-\widehat T_d\|_F}{\sqrt{n_dp}}.
$$

Lower error means the representation preserves more of the common expression target under the fixed readout family. This measures control-cell fidelity, a separate question from perturbation forecasting. This decoder formulation is a planned evaluation, pending implementation correspondence and observed results.

### 6. Factorial main effects and interactions

For each scalar metric, let $m_{lgs}$ denote its summary in the corresponding arm. The mean library-normalization effect averages the four paired changes at fixed log and variance settings:

$$
E_l=\frac{1}{4}\sum_{g=0}^{1}\sum_{s=0}^{1}(m_{1gs}-m_{0gs}).
$$

The library-by-log interaction averages the change in the log effect across both variance settings:

$$
E_{lg}=\frac{1}{2}\sum_{s=0}^{1}
\left[(m_{11s}-m_{10s})-(m_{01s}-m_{00s})\right].
$$

For example, if log1p raises separation by 0.02 with library normalization disabled and 0.08 with it enabled at a fixed variance setting, their interaction in that setting is 0.06.

In general, index the factor set by $F=\{l,g,s\}$, choose a nonempty subset $J\subseteq F$, and write $x=(l,g,s)\in\{0,1\}^3$. The seven contrasts follow from the signed differences:

$$
E_J=\frac{1}{2^{3-|J|}}\sum_{x\in\{0,1\}^3}
(-1)^{|J|-\sum_{j\in J}x_j}m_x.
$$

The formula produces three main effects, three two-factor interactions, and one three-factor interaction. Retain rational interval endpoints through the calculation; subtract opposite endpoints when an arm has a negative coefficient. Report each arm's denominator and population alongside the contrast. The [factorial Lean checker](../../lean/CnmfFactorialContrasts.lean) implements this exact interval arithmetic.

## Execution

The [representation launcher](../../scripts/cnmf_representation.py) declares the VIPER preparation and eight independent fit runs. All fits consume the same training artifact and publish `candidates` from stage `fit_representation` before downstream scoring. Resume interrupted sweeps using their external receipt directories. Commit and push a new source revision before each new launch.

For scientific scoring, use the frozen CNMF-01 primary and unfiltered density policies, all-cluster and covered populations, complete separation inventories, both Dixit reference resolutions, predeclared split-half recovery, and the common-target reconstruction. Preserve exact measurement enclosures and record matching and population verification separately from scalar metric proofs.

## Results and interpretation

As of BAMI revision `0aad8cffa4da8542e59df8145afb6625d10e0e0d`, the preparation and all eight fit manifests report success. This records the manifest status of each fit. Independently authenticate the candidate payloads, verify the downstream measurement and replay receipts, and append the observed results with their exact producing run and output references before making scientific claims.

Select a Pareto shortlist using the [campaign protocol](../cnmf_ablation/JOURNAL.md) and [contract](../../contracts/cnmf-ablation.md). Higher separation after discarding programs can trade off against distinct-restart coverage, split recovery, common-target fidelity, or external reference agreement. Advance at most two distinct leading representations, retain the count-variance reference, and freeze the shortlist before nuisance regression in CNMF-03. Reserve confirmation cells for the frozen protocol.
