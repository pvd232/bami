# Independent restart reference and first public compiler calls

BAMI base f527a0e, reference candidate 0b9410f, VIPER f3be66aa, macOS arm64,
Python 3.14.6, Lean 4.37.0. The isolated reference reproduced all 1,978 rows,
including 1,616 differences from subtracting two previously rounded scores.
Its output matched the archived reference byte for byte.

The [Mac comparison](mac-parity.json) covers the existing prepared bank and
independent Lean calculation. All 13,846 fields matched. The replayed report
agrees with the [Linux result](../../../../reports/schema-compiler-2026-12-17/parity.json).
The first attempt to use a historical report as a current registry failed its
diagnostic identity check. The fresh run passed with the historical report as baseline.

The [public compiler](../../../../src/bami/diagnostics/compiled_restart.py)
matched all seven fractions and binary64 outputs independently for programs 13
and 15 at restarts 5/6 and 5/7. Full compiler panel verification remains open.

## Reproduce

Use the [reference setup](../../../../lean/Reference.md). Build
`lake build verifyPortableOutput` in the pinned VIPER Lean project and copy
the binary to the path returned by `viper._portable_run.installed_checker()`
in the BAMI environment. Set VIPER_CHECKER_SHA256 to the approved build hash.
Use the [report inputs](../../../../reports/schema-compiler-2026-12-17/README.md)
and a fresh BAMI_REPORT directory. The reference suite passed 11 tests and the
second command for pytest passed 12.

```sh
(cd lean && lake build Bami.Certification.Reference restartScores && lake env leanchecker -v Bami.Certification.Reference Bami.Certification.Selection && lake -q lean VerifyAxioms.lean)
python -m pytest -q --tb=short tests/programs/test_portable_reference.py
python -m viper._portable_radix
python scripts/restart_report.py "$BAMI_REPORT" --inputs "$BAMI_PORTABLE_INPUTS" --archive "$BAMI_PORTABLE_INPUTS/../diagnostics.bin"
python scripts/restart_report.py "$BAMI_REPORT" --replay
python scripts/check_restart_parity.py results/baseline "$BAMI_REPORT"
python -m pytest -q --tb=short tests/programs/test_{compiled_restart,restart_parity,portable_report,scientific}.py
```
