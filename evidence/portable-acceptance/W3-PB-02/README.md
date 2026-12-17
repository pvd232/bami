# Independent Mac reference replay

Applied the eight-file implementation from candidate `0b9410fe049138eafd29c1b18517b441aed9fcbf` on the scientific results branch. All 11 tests passed under Python 3.14.6 and Lean 4.37.0. The module build, replay, axiom audit, documentation checks, Ruff and Pyrefly passed. See the [reproduction instructions](../../../lean/Reference.md). The published revision for compiler planning is e5bc4457. Amendment A has a separate candidate identity in the [acceptance checklist](../../../checklists/portable-acceptance.md).

The isolated standard-library evaluator reproduced `46a659d3e09619824778f191056d1a5687266088ec81c833dd0ec2b2593e46ef` for 1,978 canonical lines. Private data, numerical outputs and raw logs stay outside the repository. The manifest pins source files and the tests. This evidence covers a Mac implementation candidate.
