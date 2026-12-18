# Agreement of control programs across restarts

The comparison uses the same fitted candidate vectors, assignments and 51 program pairs as the original dot-product diagnostic. The original control fit is 01M9T4BSFRVMK5YZMV0935DDT6. The only change to the scoring rule is normalization of each candidate at comparison time.

| Saved VIPER run | ID |
| --- | --- |
| True cosine | 01MA5BMMX54TYC7QWYDHX6JW5S |
| Recurrence | 01MA5BPWJE4D9H7H5GM9SKDDR4 |

All 19 programs were retained by the original threshold. Six occurred in all 12 restarts. Mean coverage was 103/114. True cosine averaged 0.7445152542501516 across retained programs. Each program contributed equally, with equal weight for each represented restart pair within a program. The mean original minus swapped cosine was 0.14079552435012435 across 1,978 eligible comparisons. The original assignment won 1,937 comparisons, the swap won 41 and zero tied. All winners agreed with the original arithmetic. The comparison set reuses the same programs and restarts.

## Verification

VIPER records the summary as a native observation in a diagnostic. It certifies the four recurrence calculations and division of the supplied counts (1,937/1,978). The independent Lean program reads the binary32 vectors, assignments and program pairs from the authenticated archive. The replay compares every group score, bound, sign, binary64 word, key, program score and aggregate with the stored report. It also reconstructs the original dot-product reference and checks the original digest. The generated similarity.tex carries the independently checked values. The VIPER receipt binds its bytes along with the paper source, five certified macros and rendered PDF. This comparison evaluates the archived fit. Training and generalization are outside its scope.

## Replay in the BAMI checkout

Use the environment with VIPER 0.7.6b5, the project Lean toolchain, Poppler and the two saved VIPER runs available in the catalog and store. Keep the four pinned files under inputs/ (control_programs.npz, fit-metadata.tgz, program-pairs.csv and restart-comparisons.csv). A Git checkout alone omits the private archive and local store.

```bash
source .venv/bin/activate
python -B -m scripts.verify_restart_similarity --run 01MA5BMMX54TYC7QWYDHX6JW5S --coverage-run 01MA5BPWJE4D9H7H5GM9SKDDR4 --check
```

Omit --check to regenerate the paper using latexmk and pdflatex. Use the combined verifier for Section 2.1. The earlier control_coverage.py entry point builds the recurrence-only paper.

The focused suite uses python -m pytest -q tests/programs/test_restart_similarity.py tests/programs/test_restart_coverage.py. The replay uses VIPER's parallel Lean executor.
