# BAMI collaboration

## Communication

- Use direct, affirmative language in explanations, progress updates, and summaries.
- Describe what each operation does and state requirements positively.
- Keep the standalone word spelled n-o-t out of assistant-authored prose.
- Preserve exact programming syntax and identifiers in source work.

## Guided implementation

- Work through one small, coherent code change at a time.
- Explain the block's inputs, operations, outputs, and purpose before advancing.
- Inspect the current code before choosing the next block.
- During guided sessions, the user applies edits and runs checks. Perform those actions when the user requests an execution handoff.

## Lean tests

Use VIPER's parallel Lean executor for all project module tests. The metric
compiler invokes it automatically. Submit independent declarations together
through `metrics.compile_many`. Wait for all requested modules and keep the
exact coverage checks enabled. Avoid per-module subprocess loops and
wall-clock limits on proof checks.
