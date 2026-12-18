# Similarity of retained control programs

Programs **13 and 15** have the highest cosine similarity in this fit,
**0.8998083548180015**. Their weights occupy rows 7 and 8 of the original
matrix. The median cosine across all 171 distinct pairs is 0.688082.
These scores compare fitted centers. Stability across restarts is a separate
quantity.

![Cosine similarity by program ID. The outlined square marks the highest score.](centers.svg)

Each square represents one original measurement. The lower triangle follows
the source row order, with program IDs on each axis. Open [centers.svg](centers.svg)
in a browser and hover over a square for its score and observation number.

## How similar are the centers relative to restart stability?

For 51 of 171 pairs, the cosine between centers exceeds both clusters’
mean similarities across restarts. Those pairs involve 14 of 19 programs.
For example, the within-cluster means for 13 and 15 are 0.693 and 0.689.
To reproduce the count, join each measured pair to the
[restart statistics](../control-programs-2026-12-14/control_program_diagnostics.csv)
by `program_id` and count scores strictly above the larger `mean_cosine`.
Averaging members into centers can itself increase similarity. This
comparison flags pairs for closer inspection and leaves the question of
biological independence open.

## Reproduce the comparison

Follow the [saved-fit instructions](https://github.com/pvd232/bami/blob/d2641ae8e8465c1a3cb61b873b367467b67db380/README.md#verified-center-comparison)
using the [matching VIPER revision](https://github.com/pvd232/viper/commit/0fe4dd9900a65b3a29de1b44f787497fcb521ffe).
Use `--policy bitwise --all-pairs`. The CLI produces a row for each measurement in
`diagnostic.svg`. This matrix summarizes the same recorded values. The two
workers agreed on the ordered inputs and on every binary64 result. A
separate direct NumPy calculation matched each result on this Linux CPU.

On an Apple M1, both workers also matched the local NumPy calculation.
Across hosts, 138 of 171 results differed at the bit level. The largest
absolute difference was 8.88 × 10⁻¹⁶. The pinned environment lets us
identify the numerical implementation that produced each score. Bitwise
agreement here applies within each tested environment.

| Evidence | Identity |
|---|---|
| Control fit | `01M9T4BSFRVMK5YZMV0935DDT6` |
| Diagnostic | `01M9X89ZDCHAD8KRA3XYJZQT4R`, attempt 1, `inspect_control_programs` |
| Observations SHA-256 | `ae976623f1827e2023fda754b7da11b0e8bd246b60aebdb666e10cf36da6827c` |
| Linux checker SHA-256 | `fd56a09be5601e98369c48fcc3be42be1f280e2b64cf1d24640f785bef972e86` |

The saved inputs and execution records remain outside Git. A new invocation
creates its own run and record digest.
