# Control-state projection and solver checks

## Which cells enter each calculation?

[RICO's row selection](https://github.com/pvd232/rico-rebuild/blob/671a72b8a082c382bf8f8311bd277b89aef8c167/src/rico/domain/control_state.py#L315-L360) and
[original-cell restoration](https://github.com/pvd232/rico-rebuild/blob/671a72b8a082c382bf8f8311bd277b89aef8c167/src/rico/domain/response_populations.py#L120-L210)
determine the populations. Every row has a unique cell identity and one label.
Let $U$ be all original cells, $Q$ the subset retained by QC, and
$C,F,T,H$ the disjoint subsets of $U$ labeled control, FIT, TUNE and HOLD.
A treated cell belongs to a split through its perturbation gene.
The frozen control-training subset $C_{train}$ lies inside $Q\cap C$.

- Learn the transform and program bank from $C_{train}$.
- Project $P_0=Q\cap(C\cup F\cup T)$ onto the frozen bank.
- Restore $P_1=(F\cup T)\setminus Q$ when constructing original-cell population responses.
- Estimate whitening statistics and supply matching donors from $Q\cap C$.
  FIT supplies supervised targets. TUNE supports selection.

The two projection passes are disjoint. Their union is $(Q\cap C)\cup F\cup T$
and excludes HOLD. This assumes the QC subset exactly matches the saved first-pass
rows for controls and eligible treatments. RICO uses cell identity to recover
missing rows. [Lean](../../lean/Bami/Solvers.lean) proves the set identities
for the stated eligibility predicates. The bank check uses development controls alone.

## Coordinates and solver contracts

For arm $a$, let $D_a$ be its retained primary centers transposed, with $p_a$
feature rows and $k_a$ program columns. For cell $i$, use the training transform
$\phi_a$ on its counts and full-library size to obtain $x_{ia}\in\mathbb R^{p_a}$.
Each coefficient vector satisfies the target specification

$$
h_{ia}\in\underset{h\in\mathbb R_{\ge 0}^{k_a}}{\arg\min}\;
\lVert D_a h-x_{ia}\rVert_2^2.
$$

The fitted [NB10 and Linear Double transforms](https://github.com/pvd232/bami/blob/0f8b8b34be6b02efdf93145774cee7c83e1097f8/src/bami/data/cnmf_detection.py#L130-L192)
preserve both residual channels, ordered positive then negative. Linear Double
doubles the negative magnitudes. NB10 here means `nb10_full`, the count residual
with dispersion 10. The separate detection-probability variant has a different bank.
[Poisson Clip](https://github.com/pvd232/bami/blob/0f8b8b34be6b02efdf93145774cee7c83e1097f8/src/bami/data/cnmf_background.py#L44-L68)
keeps the positive part of the Poisson Pearson residual. The normalized-log
response panel is a separate outcome axis. Program columns are specific to each bank.

For NNLS, $g=D^\top(Dh-x)$ must be nonnegative at zero coefficients and zero
elsewhere. Lean proves that feasibility and these exact conditions imply global
optimality by expanding the squared loss for an arbitrary competitor. The GPU
uses the Gram spectrum for momentum and step size. Binary64 iterates are rounded
to binary32 and their direct residuals checked in binary64. A small update alone
can signal stagnation. Require both the update bound and the KKT bound.

Ridge permits signed coordinates. Lean proves the normal equations imply
optimality with a positive penalty. The implementation solves once for the
encoder in binary64 and caches a binary32 projection. Randomized SVD finds a
right subspace. Lean proves the energy decomposition assuming orthonormal
columns. The randomized approximation quality and floating-point arithmetic
remain empirical. Keeping a one-batch input resident reduced input passes from
six to one at two power iterations. Larger inputs retain streamed batches.

The K-means approach that transfers here is a fast GPU candidate followed by
an independent check. Its exact integer centroid accumulator handles sums of
nonnegative values. Signed products and matrix factorizations require different
error checks. The solver tests replay small exact Python outputs from both
devices through VIPER and Lean. The development controls use numerical checks.

## Observations on one NVIDIA L4

The same 1,039 development controls were reused across arms. The original
implementation is commit `00de9a6`. The revised implementation is `dff57bf`.
The table counts rows exceeding an absolute KKT tolerance of $10^{-5}$ at
1,500 steps. The coefficient errors use SciPy NNLS and a NumPy binary64
ridge solve at penalty 0.001 as independent references.

| Arm | Features | Programs | Original failures | Revised failures | Max NNLS error | Max ridge error |
|---|---:|---:|---:|---:|---:|---:|
| NB10 full | 4,000 | 28 | 6 | 0 | 3.32e-6 | 2.73e-5 |
| Linear Double | 4,000 | 24 | 237 | 0 | 1.35e-6 | 5.20e-6 |
| Poisson Clip | 2,000 | 27 | 17 | 0 | 3.64e-6 | 1.72e-5 |

Median elapsed milliseconds from seven synchronized, warmed calls on resident
inputs, alternating forward and reverse order. Preparation, compilation and
external CPU checks are excluded. Timings are local engineering measurements.

| Arm | RICO 1,500 | BAMI 1,500 | BAMI 256 |
|---|---:|---:|---:|
| NB10 full | 298.58 | 176.49 | 33.07 |
| Linear Double | 313.91 | 202.44 | 36.81 |
| Poisson Clip | 314.57 | 196.81 | 35.23 |

The 256-step solves also passed all 3,117 KKT checks and SciPy comparisons.
The maximum coefficient errors agreed with the 1,500-step results for each
bank. Use 256 as an initial budget and check each new batch before accepting
it. Treated-cell performance and downstream matching remain unmeasured.

## Reproduction

Each candidate and consensus pair uses the primary centers supported by at least
nine of twelve restarts. Resolve the `candidates` and `consensus` outputs through
VIPER using these producing runs. The development SHA-256 is
`9b3e35555b0ca93e46c9fdf65b71c75012197346d07f8730c469d277fa7473c7`.

| Arm | Candidate run | Consensus run |
|---|---|---|
| NB10 full | `01MA8WGPKZFNMEQGMSZW52BZSD` | `01MA8ZCWT502ENNBSBM60PB8KY` |
| Linear Double | `01MA8W3G4P93G0T585KEDVDBB5` | `01MA8WM4HZVYVMN5604FBFSWHW` |
| Poisson Clip | `01MA8PFAZXYN4Y50ZEPSQD6S36` | `01MA8PG21AA8V6224TS3CCZWZE` |

```sh
python -m pytest -q tests/solvers
python scripts/check_solver_banks.py development.npz candidates.npz consensus.npz --iterations 1500
python scripts/check_solver_banks.py development.npz candidates.npz consensus.npz --iterations 256
```
