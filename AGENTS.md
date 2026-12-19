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

## Experiment journals

- Include a populated **Inputs and provenance** section with exactly one `Run ID:` field matching the verified producing run. List each input artifact's producing run ID, stage, and artifact name, or its pinned external digest.
- Include a populated **Methods** or **Formal methodology** section. Prefer Question, Results, Interpretation and decision, and Evidence and verification scope where useful. Use explicit mathematical domains, index sets, and dimensions for formal methods.
- Use `$...$` for inline math and standalone `$$` boundaries for display math.
- Run `python -m viper.markdown_math path/to/JOURNAL.md` before publishing or committing a journal. Preview the rendered formulas as well.
## Authorized experiment execution

When Peter authorizes implementation or an experiment run, carry out routine
task-scoped repairs autonomously, including generated Lean reference refreshes,
source corrections, dependency checks, focused validation, and committing and
pushing the exact source revision before execution. Continue through the
declared experiment and its evidence/journal publication without repeated
approval requests for these ordinary steps. Preserve unrelated work, the
approved scientific protocol and certification gates. Seek a decision for
material scope changes, scientific choices that remain unresolved, or
destructive operations. User-directed guided editing remains available when
Peter asks to enter code himself.
