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

## Reproduce the comparison

Follow the [saved-fit instructions](../../README.md#verified-center-comparison)
using the [matching VIPER revision](https://github.com/pvd232/viper/commit/6aa235d5233ca412954fe9981bf318d900234c68).
Use `--policy bitwise --all-pairs`. The CLI produces a row for each measurement in
`diagnostic.svg`. This matrix summarizes the same recorded values. The two
workers agreed on the ordered inputs and on every binary64 result. A
separate direct NumPy calculation matched each result on this CPU.

| Evidence | Identity |
|---|---|
| Control fit | `01M9T4BSFRVMK5YZMV0935DDT6` |
| Diagnostic | `01M9WDRCT8PK2A5E7Q05GQG56C`, attempt 1, `inspect_control_programs` |
| Observations SHA-256 | `01cd39eea953b58340a096ba569a27b713b103ec95391193a6bb5a281f41faae` |
| Linux checker SHA-256 | `bf4c9eb0d34bf1444e12846d76e43f8b0e6f59e4509850d174687f81c2b9c10b` |

The saved inputs and execution records remain outside Git. A new invocation
creates its own run and record digest.
