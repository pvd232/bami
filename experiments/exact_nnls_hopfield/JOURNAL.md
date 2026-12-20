# Exact control coordinates and response prediction in K562

## Question

Which frozen control representation gives the best predictions for unseen
TUNE perturbations under the same matching, response dictionary, annotation
and Hopfield training procedure? Can a fast support proposal plus exact
integer arithmetic deliver correctly rounded NNLS coordinates at this scale?
This is the prospective protocol. Review precedes production execution.

## Inputs and provenance

Run ID: <producing run ID from resolved.yaml>

VIPER binds this template on completion. Record the executed BAMI commit,
VIPER revision, lockfile, hardware, compiler and GMP versions, seeds, ordered
axes and resolved artifact digests with the run. Stop on unavailable inputs,
identity mismatches, duplicate barcodes, inconsistent feature order or overlap
between splits. The solver reference is BAMI `0a5d3bb`. The methodological
reference is [RICO](https://github.com/pvd232/rico-rebuild/tree/671a72b8a082c382bf8f8311bd277b89aef8c167/src/rico/domain).
Reconstruct from the source arrays in BAMI.

| VIPER producing run | Stage | Artifact |
|---|---|---|
| `01MAAF9E0YD1V8D717AYSPR1GP` | register_k562_atlas | atlas, lineage |
| `01MA7BHKNKKQJR1FBTFWGSFT2H` | register_response_sources | slim_atlas, response_panel |
| `01MA8M20VD0QMW1VEKM1NTSPXP` | build_gene_catalog | gene_catalog |
| `01MA8M20VD0QMW1VEKM1NTSPXP` | build_annotation_matrix | annotation_matrix |
| `01MAAHDZ0F0CAPDNEMKS7VXDE4` | build_gene_partitions | rico_partition_source, gene_partitions |
| `01MA8WGPKZFNMEQGMSZW52BZSD` | fit_nb10_full | candidates |
| `01MA8ZCWT502ENNBSBM60PB8KY` | fit_shared_consensus | consensus |
| `01MA8W3G4P93G0T585KEDVDBB5` | fit_linear_double | candidates |
| `01MA8WM4HZVYVMN5604FBFSWHW` | fit_shared_consensus | consensus |
| `01MA8PFAZXYN4Y50ZEPSQD6S36` | fit_poisson_clip | candidates |
| `01MA8PG21AA8V6224TS3CCZWZE` | fit_shared_consensus | consensus |

### Replaying historical inputs from a fresh checkout

The table records original producer identities. The executable uses ten
immutable VIPER cloud URIs from `config/exact_nnls_runs.json` for the raw
atlas, both response files, the catalog, the prior, the HGNC split and the six bank files. These resolve
without a local catalog. The two historical inputs have explicit identity checks.

- The original `download_k562.atlas` from `01M9TJMCVBG8K0FAWF0AAE3MRC`
  used a legacy storage layout. The one-time registration in `2f08da3`
  authenticated the terminal document, successful attempt, download record
  and raw bytes. Its lineage receipt preserves the original selection.
  The experiment reuses this artifact directly. The atlas is Figshare
  file 35773219, 10,661,879,995 bytes, SHA-256
  `3e5a63a9e892b21029bb55fca4e12517a49aad7af6c14133ca63d12cf68c6cee`.
- The dedicated `build_gene_partitions` stage in `243a2af` consumes the
  published `gene_catalog` above and the original RICO declaration in
  `config/rico_gene_partitions.json`. It preserves the latter verbatim as
  `rico_partition_source`, SHA-256
  `e8ae9a66809fedef05348d29d56529c7887f9b2769185a1c2e944984f7e7b5dc`.
  The stage translates each symbol to an HGNC identifier in place, checking
  unique assignments and complete catalog coverage. Its `gene_partitions`
  output reproduces the ordered lists from historical run
  `01MA90DMP84PYZ9ABK74YJ4YRM`, SHA-256
  `efaae8ef11526d3906ba48546def9a4316537624166a2bb77ca2f4e139fcc07d`.
  `prepare_cohort` takes that published output directly through VIPER and
  checks its digest before assigning cells. Both files remain independently
  recoverable from the new producer run.

Additional SHA-256 checks, candidate followed by consensus in each arm.

- NB10 full `befd3d595777dedd6003410a428ab08c572ec28fa58cfc48a20edaa9fc3cf3b5`
  and `9b4f903b38ba5a7b80905a597e1bf1f0b8e2f5a655462db117aeb75c99876ab1`.
- Linear Double `093930433c202fce384321a073615a5013d5a7e574a5005e19258331828abfed`
  and `dde67e696f260f248ffb97840a271c1ddf328ac070ed86e2daff26b6c707a4c2`.
- Poisson Clip `1c7cfd266a6bc3b5c65ef6d262cf5d8962898a5e4ae611b3c2c1e344dfe0ed08`
  and `15146ca6de9b811b6139b43903ec656aeecce39321ddb4d447529ef215c1c94c`.
- Development controls `9b3e35555b0ca93e46c9fdf65b71c75012197346d07f8730c469d277fa7473c7`
  serve only the engineering benchmark.

## Methods

### Cell and gene membership

Index original cells by unique barcode in $U$. Let $Q$ denote QC survivors.
Control $C$, FIT $F$, TUNE $T$ and HOLD $H$ are disjoint subsets of $U$.
Assign treated cells through the perturbation symbol, canonical HGNC identity
and fixed 1,703 / 82 / 272 gene partition. Verify coverage and disjointness.
Only training controls inside $C\cap Q$ determine the three banks. All QC
controls supply donors and the whitening fit. Project in two disjoint passes.

$$
P_0=Q\cap(C\cup F\cup T),\qquad P_1=(F\cup T)\setminus Q
$$

Restore any missing eligible treatments from original counts by barcode.
Allow an empty restoration pass. The union is $(C\cap Q)\cup F\cup T$.
Exclude HOLD from projection, fitting, selection and reporting. Expect
roughly 10,462 QC controls and 299,694 treated rows before split filtering.
Report observed counts. The initial 10k NNLS estimate covers donors alone.
Matching requires additional treated coordinates in the same space. The
roughly 290k response estimate is a planning scale. Only FIT residual rows
enter dictionary fitting. Count TUNE separately.

### Frozen banks and transformations

Reuse 12 restarts of 30 programs, 500 fit steps and seed 9. Primary exact
Lloyd consensus uses ten starts, three-neighbor density threshold 0.7214 and
support in at least nine distinct restarts. Preserve covered center order,
transpose to obtain $D\in\mathbb{R}^{p\times k}$ and refit coefficients
directly. Discarded clusters supply zero columns to this decoder.

For each control-panel gene, use raw count $c$, full library size $L>0$,
training rate $r$ and $\mu=Lr$. Linear Double uses training standard deviation
$s$ and fitted intercept $b$. Split signed residuals into positive magnitudes
followed by negative magnitudes, in the same ordered 2,000 genes per channel.

| Arm | Residual | Channels | Features | Programs |
|---|---|---|---:|---:|
| NB10 full | $(c-\mu)/\sqrt{\mu+\mu^2/10}$ | both | 4,000 | 28 |
| Linear Double | $10000c/(Ls)-b$ | both, negative doubled | 4,000 | 24 |
| Poisson Clip | $(c-\mu)/\sqrt{\mu}$ | positive only | 2,000 | 27 |

NB10 uses counts. The detection variant is outside the comparison. Freeze
the finite binary32 decoder and transformed row $x$ at this boundary.
Keep response log expression on its own ordered 5,000-gene axis.

### Exact projection and independent replay

For each cell solve the following problem with $h\in\mathbb{R}^k$.

$$
\min_{h\geq 0}\ \Vert Dh-x\Vert_2^2,\qquad g=D^\top(Dh-x)
$$

1. Check full column rank by exact positive Gram pivots once per bank.
   This makes the minimizer unique. Use 256 GPU iterations to propose the
   positive indices. CPU SciPy can also propose a support. A tolerance
   controls proposal cost only.
2. Decode binary32 words as integer multiples of $2^{-149}$. Share the
   Gram matrix across rows. Solve the restricted normal equations with GMP
   fraction-free Bareiss elimination. Recover a common positive denominator
   $d$ and integer vector $z$ with $h=z/d$. Inactive entries are zero.
   Check empty supports too. Repair a failed proposal or stop the run.
3. Independently reconstruct the exact products in Lean from original
   words. Require $h_j\geq0$, $g_j\geq0$ and $h_jg_j=0$ for every index.
   These are sufficient for global optimality by `Bami.Solvers.nnls`.
   Validate every output word against VIPER's rational binary64 rounding
   rule. Reuse the portable decoder and encoder contract. Keep numerical
   optimization outside the trusted arithmetic.
4. Store binary64 coordinates rounded once to nearest, ties to even.
   The rational witness has zero optimization error. Each finite rounded
   coordinate incurs at most half an ulp, with subnormal spacing at zero.
   For the GPU proposal $u$, report the maximum discrepancy to the rounded
   solution. An exact coordinate error is $|du_j-z_j|/d$ for dyadic $u_j$.
   This supersedes a tolerance-only coefficient bound. Reject nonfinite
   outputs, altered words, missing rows or a failed checker before release.

### Matching and response dictionary

Center coordinates and whiten with QC control covariance plus $10^{-4}I$.
For each perturbation separately, use squared whitened Euclidean distances
divided by $k$ from treated cells to the common control donors. Use uniform
masses, unbalanced Sinkhorn entropy 0.5, relaxation 1, up to 60 iterations
and convergence diagnostic at $10^{-5}$. Normalize each transport row to
sum to one. Retain convergence and weight-concentration diagnostics.

Subtract the donor-weighted log1p counts per 10,000 from each treated
response vector. Save perturbation means and a global-control-mean baseline.
Fit a centered, signed randomized SVD of rank 210 to FIT **cell residuals**.
RICO's Hopfield dictionary uses FIT population means. The cell design gives
larger populations more weight and retains within-perturbation variation.
Freeze the mean and directions, fit the ridge encoder with penalty 0.001,
and encode FIT and TUNE population means. Save singular values, reconstruction
errors and the ordered gene axis. Ridge and SVD remain numerical here.

### Annotation prior and prediction

Keep all 6,766 columns in HGNC row order. Expect 676 HGNC groups, 1,279 /
3,372 / 977 GO columns and 462 UniProt keywords, 62,177 memberships and
five empty rows in the canonical 2,057-gene matrix. Use this fixed vocabulary
without frequency pruning. Fit standardization on FIT, retaining constant
columns with unit scale. Learn a supervised ridge map from annotations to
64 FIT response components (Family64). Use out-of-sample FIT features to
limit self leakage. Freeze the FIT map for TUNE queries. The implementation
uses the first 64 dictionary coordinates, unit ridge penalty and analytic
leave-one-out predictions conditional on shared FIT scales and dictionary.
Each query excludes its own target from this ridge regression. Other FIT
queries can still depend on that target. Only TUNE assesses transfer.

Proposed training defaults for review are seed 123457, hidden width 384,
latent width 128, temperature 0.075 and AdamW for 180 epochs at 0.0002
with weight decay 0.001. Use separate query and key networks, FIT support
values only and a masked self-match during FIT. Hold budget, split, prior
and seed constant across arms. Decode predictions to response genes.
Use the final epoch for each arm. Compare per-perturbation Pearson correlations
on TUNE against matched mean residuals with equal gene weight. Record RMSE
and global-baseline comparisons too. Reject undefined correlations. These
endpoints are proposed for review. Matching changes the target across arms,
so also compare on the common global-control target.

## Results

Pending. Preserve counts by pass, arm and split, active-set sizes, corrections,
KKT and rounding rejections, timing by stage, peak memory, residual summaries,
training histories, per-gene predictions and paired TUNE scores. Record failures
even when an arm yields no publishable result.

### Prior engineering observations

[Earlier L4 checks](../../reports/solver-checks/README.md) covered 1,039
development controls. At 1,500 steps the original solver exceeded the
$10^{-5}$ KKT threshold on 6 / 237 / 17 rows in table order. The revised
solver had zero failures at 1,500 and 256 steps, with maximum SciPy
discrepancy 3.64e-6. Warm median milliseconds for original / revised /
256-step calls were 298.58 / 176.49 / 33.07, 313.91 / 202.44 / 36.81 and
314.57 / 196.81 / 35.23 respectively. These exclude preparation and checking.

A preliminary local Poisson-only probe found 1,038 distinct supports in
1,039 rows, median active size 17 and maximum 25. Python took 10.589 s.
GMP medians at 1 / 2 / 4 / 8 workers were 1.41676 / 0.74254 / 0.40376 /
0.37833 s. The last is about 28 times faster than Python. Linear extrapolation
gives 3.6 s per 10k and 109 s per 300k for this arithmetic alone. Proposal
cost around 1.47 s per probe and independent Lean replay are additional.
Repeat at all four worker counts on identical inputs. Compare output bits,
separate preparation, transfer, proposal, exact recovery, verification and
write times, and report hardware. Choose GPU deployment from end-to-end cost.

## Interpretation and decision

Require all three arms to pass the same checks. Rank by mean TUNE correlation,
report paired differences and baseline sensitivity, and flag ties or conflicting
rankings. The previous RICO study used HOLD. Treat this as comparative evidence.
Reserve any further HOLD analysis for a separate decision.

## Evidence and verification scope

Replay Lean through VIPER, test corrupted supports, signs, rank, bit patterns,
row membership and order, and exercise tiny end-to-end fixtures before scale.
Preserve input references, exact witnesses, output words, diagnostics and
model artifacts. Bind publication claims to verified VIPER metric results and
the completed run. The checker addresses exact NNLS for supplied input words.
Upstream transformations, GPU instructions, transport, SVD, training and
statistical generalization lie outside this arithmetic guarantee. Publish
only after reviewing coverage, numerical diagnostics and input identity.

## Review and execution

Use a BAMI environment with the matching VIPER source checkout, Lean toolchain,
C++17, GMP development files. The native builds stay under
`lean/.lake`. The optional `GMP_PREFIX` selects the GMP installation.
From the repository root, review the graph, replay proofs and run fixtures.

```sh
python scripts/hopfield/run.py
python scripts/hopfield/verify.py
python -m pytest -q tests/hopfield tests/solvers
```

With VIPER cloud read access, `python scripts/hopfield/run.py --resolve`
binds the pinned artifacts without training. After review, the following
command runs all arms and prints the resolved run path and TUNE ranking.

```sh
python scripts/hopfield/run.py --execute --device cuda --workers 8
```

Use `scripts/hopfield/benchmark.py` with the development NPZ for the separate
CPU scaling study. Use `scripts/hopfield/replay.py` on a saved projection
HDF5 file for arithmetic replay. VIPER authenticates artifact identity and
the cohort validates label order. File-only replay checks the supplied rows.
The numerical model uses the final epoch and full-batch FIT code MSE.
VIPER certifies the mean of supplied numerical values. The underlying
squared errors and correlations remain floating-point computations.
