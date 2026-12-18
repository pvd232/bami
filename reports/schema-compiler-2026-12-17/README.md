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
