# Solver verification

These tools run separately from control-program fitting. Run the commands from the repository root in the BAMI environment. The recorded inputs belong to the earlier development comparison. New fits have their own VIPER identities.

| File | Purpose | Inputs and output |
|---|---|---|
| [verify.py](verify.py) | Replay VIPER arithmetic and the BAMI solver proofs, then compile the two NNLS executables. | The pinned VIPER checkout, Lean, C++17 and GMP produce `exact_nnls` and `check_nnls` in the Lean build directory. |
| [benchmark.py](benchmark.py) | Time exact NNLS recovery and independent Lean replay at 1, 2, 4 and 8 CPU workers. | The development controls and six VIPER references in [bank_runs.json](bank_runs.json) produce timing records on stdout. CUDA accelerates the proposed support only. |
| [check_solver_banks.py](check_solver_banks.py) | Compare GPU NNLS and ridge results against SciPy and NumPy. | Development controls, candidates and consensus for one bank produce one JSON record per invocation. |
| [development.jsonl](development.jsonl) | Preserve the six historical numerical checks. | Three banks at two iteration budgets. These are separate from the timing experiment and the Lean proofs. |
| [replay.py](replay.py) | Independently check previously saved NNLS results without running the solver. | An archived HDF5 file supplies the program matrix (`decoder`), cell IDs (`barcode`), input rows (`x`), rational certificates (`witness`) and binary64 coefficients (`h`). |

[exact_nnls.cpp](exact_nnls.cpp) uses GMP to recover a rational solution for the proposed active coordinates. [exact.py](../../src/bami/solvers/exact.py) submits the input bits and certificates to [Lean](../../lean/Bami/ExactNNLS.lean). Acceptance covers optimality and the final binary64 rounding of the supplied solution. The floating-point GPU iterations are evaluated separately.

```sh
python scripts/solvers/verify.py
python scripts/solvers/benchmark.py development.npz --device cpu
python scripts/solvers/replay.py projection.h5
```

The replay command requires a saved projection from the archived experiment. The control pipeline ends before projection. For the historical comparison, use the original `development` output of `prepare_cnmf_expression` with the digest below. The current pipeline partitions controls after CellQC. Its development rows and gene panel can differ from the historical inputs.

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
keeps the positive part of the Poisson Pearson residual. Program columns are specific to each bank.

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

| Arm | Original 1,500 | BAMI 1,500 | BAMI 256 |
|---|---:|---:|---:|
| NB10 full | 298.58 | 176.49 | 33.07 |
| Linear Double | 313.91 | 202.44 | 36.81 |
| Poisson Clip | 314.57 | 196.81 | 35.23 |

The 256-step solves also passed all 3,117 KKT checks and SciPy comparisons.
The maximum coefficient errors agreed with the 1,500-step results for each
bank. Use 256 as an initial budget and check each new batch before accepting
it.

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
python scripts/solvers/check_solver_banks.py development.npz candidates.npz consensus.npz --iterations 1500
python scripts/solvers/check_solver_banks.py development.npz candidates.npz consensus.npz --iterations 256
```
