# BAMI restart replay with the integrated VIPER compiler

The [locked environment](../../uv.lock) uses [VIPER f3be66aa](https://github.com/pvd232/viper/commit/f3be66aa8bdee522e2f9cd0db4bbed42a0435552).
The [CPU receipt and comparison](parity.json) cover 1,978 comparisons, 13,846 fields,
64 groups, 41 reversal links and four views. Both numerical files matched the
frozen baseline byte for byte. Independent Lean evaluation found zero exact
mismatches. All 1,982 publication and execution owners were fresh.

The [measurement worker](../../src/bami/diagnostics/restart_scores.py) uses
VIPER's prepared binary32 bank. The [comparison](../../src/bami/diagnostics/restart_parity.py)
authenticates each run before comparing scores, field selections, links and views.
The same-host control also matched the [previous checkpoint](../minimal-ontology-2026-12-17/library-parity.json).

## Replay

Use the [saved inputs and baseline](../minimal-ontology-2026-12-17/README.md#reproduce)
and an empty destination. The Linux CPU run used Lean 4.37.0 and Zig's Clang
driver for the native modules. All eight focused tests passed.

```sh
uv sync --locked
source .venv/bin/activate
(cd lean && lake build restartScores && lake env lean VerifyAxioms.lean)
python -m viper._portable_radix
python -m viper._portable_energy
export BAMI_PORTABLE_INPUTS="$PWD/results/source/inputs"
export BAMI_REPORT="$PWD/results/fresh"
python scripts/restart_report.py "$BAMI_REPORT" --inputs "$BAMI_PORTABLE_INPUTS" --archive results/source/diagnostics.bin
python scripts/restart_report.py "$BAMI_REPORT" --replay
python scripts/check_restart_parity.py results/baseline "$BAMI_REPORT"
python -m pytest -q --tb=short tests/programs/test_{restart_parity,portable_report,scientific}.py
```

## Developer preview on macOS

The [CPU replay receipt](preview-replay.json) records the revisions used to
verify a fresh report after extracting the archive. Both numerical streams
matched the pinned baseline byte for byte. The 13,846 fields had zero exact
mismatches against independent Lean evaluation. Across 1,978 comparisons,
41 favored the swapped assignment (2.07%) and none tied. Fifteen of the 51
program pairs had a reversal. Pair 7/21 had the most, with 9 in 36 comparisons.
The comparisons share restarts, so these counts describe this panel.

The parity check matched all 64 groups and four views under the correspondence
between original and fresh occurrences. The 1,982 new owners were distinct
and disjoint from the baseline. This check covers CPU replay. Formal host
acceptance and device verification remain open.

Extract the preview archive into `results/current` and the pinned baseline
into `results/baseline`. With the matching preview checkouts, run the two
read-only checks from the repository root.

```sh
./scripts/dev_preview.sh scripts/restart_report.py results/current --verify
./scripts/dev_preview.sh scripts/check_restart_parity.py results/baseline results/current
```
