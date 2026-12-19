# CNMF-02 shared representation grading

## Question and design

Compare the eight existing 2×2×2 representation candidate banks, without
refitting NMF. The arm bits toggle full-library normalization, log1p, and division
by training population SD, respectively. All fits use a common gene panel and
12 restarts of 30 programs each. Both leading CNMF-01 policies (unfiltered and
strict density threshold 0.7214) are scored separately, for all 30 clusters and
the subset supported by at least 9 of 12 distinct restarts.

The first scoring revision is frozen at
`bf3c226358d83eb8c0032d977a8e89b8f32aec5e`. Each arm consumes its digest-pinned
original candidate archive and both reconstructed Dixit signatures. The exact
GPU Lloyd implementation selects the smallest certified inertia among ten
initializations. Density screening and centroid/assignment checks use Lean
executables. The complete eligible cross-restart cosine contrast inventory is
independently replayed; VIPER certifies mean endpoints and coverage/rate
aggregates. Dixit one-to-one matches are checked using rational cosine
enclosures and interval-dual assignment validation in Python; Lean checks
their aggregate endpoint computations. Both resolutions are scored on the
canonical gene intersection (1,839 shared genes), with mean-z differences
primary and Welch-t sensitivity. No confirmation cells are used.

## Secondary endpoints

* **Independent recovery:** the same 32 complementary six-restart splits,
  sampled from the 462 distinct unordered splits with seed 9. Recompute
  density (one neighbor) and both ten-start consensus policies independently
  in each half. For each population, maximize total signed cosine over
  one-to-one pairs. Divide by the larger population so unmatched centers
  contribute zero; two empty populations have undefined recovery. The
  equal-weight mean over splits is the primary recovery endpoint; matched-only
  means are retained as diagnostics. The 70% coverage criterion becomes
  five of six restarts. Lean independently checks all nonempty split mean
  endpoints in one batch; VIPER certifies the aggregate mean. Persist
  half membership, centers, densities, initializations and exact inertias.
* **Common-target fidelity:** independently refit nonnegative usages with
  the selected fixed L1-normalized basis, using each arm's original
  representation and training SD. Learn a ridge decoder (lambda = 1,
  unpenalized intercept) on training-only usage to the common full-library
  normalized log1p target; apply the same decoder to development usage.
  The endpoint is sqrt(sum((target-prediction)^2)/(n*p)). Predictions and
  targets are rounded to binary32; the signed binary32 residual sum is
  checked exactly by Lean and the MSE is a certified VIPER metric.
  The numerical decoder and usage optimization themselves are not guaranteed
  exact. Preserve predictions and target coordinates as evidence.

## Decision

Compare external recovery at both resolutions together with internal
separation, consistency, coverage, independent recovery, and common-target
development RMSE; do not select a representation solely on its in-sample
separation or one reference resolution. Confirm the winner and an informative
alternative on CNMF-03 only after comparing the full panel. No confirmation
data are consumed in this stage.

## Initial verified runs

| Arm | Shared scoring VIPER run | Score SHA-256 |
| --- | --- | --- |
| 000 | 01MA83FTAJXNBT7H9GZ2VCZ76H | ddd20e38bfadd5b9e2dccf4026a09784b3da161c576a8671269c57aa7bed51dd |
| 001 | 01MA83P1M3HSG4C7WMNTZMQV69 | ca9fc2af1b82d0ac9d3303f1da08b18a8fa29b53ad6f6bf17fb7761d1950aeb1 |
| 010 | 01MA83VC28NN1DA6QYW26AHQMT | 3faffeceea47fbd9cf03f3aac044d684a8773f04be5bde8f54334b02d2d33fd3 |
| 011 | 01MA840S9DD46V5PJ8YAM7AW43 | b23ae03d88fb667527329b69137069d46df5f73e1df72790c1dc7a46f176db1a |

Local run verification completed for all four rows. The other four arms were
allocated separately. Secondary measurements are pending.

