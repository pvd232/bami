# Portable metrics · Implementation checklist

[Contract and acceptance data](../contracts/portable-metrics.md) · [VIPER baseline](https://github.com/pvd232/viper/tree/530f34701ec74f22410120ba92fb415d94f57782/lean) · [BAMI baseline](https://github.com/pvd232/bami/tree/ad46ba5c1d91aa5bb7ed53f2ceb1b1a39af73ee9)

**Start with PM-01.** The existing [cosine proof](https://github.com/pvd232/viper/blob/530f34701ec74f22410120ba92fb415d94f57782/lean/Portable/Cosine.lean) provides a worked example. These boxes track the new generalization. Work in order, keeping the current execution path available during development.

## Lean language and proofs

- [ ] **PM-01 · Typed expression language** — VIPER, proposed `lean/Portable/Expression.lean`. Represent the four prepared roles and the expanded separation formula. Accept squared distance using the same constructors. Reject a scalar in a dot product and incompatible axes. Keep all BAMI names in examples.
- [ ] **PM-02 · Exact semantics** — VIPER, Lean evaluator. Check rational constants, signs, cancellation and every coordinate. For two different unit basis vectors, identical assignments across restarts give a gap of 1, a swap gives −1 and identical programs give 0. Reject a missing role.
- [ ] **PM-03 · Compositional proof** — VIPER, Lean. Prove evaluator correctness for every constructor by induction. Replay the theorem for both example formulas and inspect its axioms. A changed subtraction order must fail on a signed example.
- [ ] **PM-04 · Verified optimization** — VIPER, Lean. Prove the four-dot and one-dot forms agree for all aligned inputs in exact arithmetic. Exercise both gap-only and full-output requests. Reject a rewrite that drops a requested intermediate.
- [ ] **PM-05 · Collections and restart means** — VIPER owns the mean and its proof. BAMI owns grouping and eligibility. Test unequal counts, repeated equal vectors at distinct positions, missing programs and a mean whose norm differs from one. Reject reordered axes and duplicate source positions.
- [ ] **PM-06 · Portable encoding** — VIPER, Lean checker and numerical backend. Prove the acceptance equivalence, existence, uniqueness and cross-host parity. Check halfway ties, exact and signed zeros, subnormals, overflow and undefined reasons. Reject two matching proposals one representable step away from the correct answer.

## Python and evidence

- [ ] **PM-07 · Python authoring** — VIPER. Compare extracted trees with independent Lean examples for separation and squared distance. Round-trip the versioned expression. Detect a changed role or constant and reject unsupported operations. Both examples use the same expression verifier.
- [ ] **PM-08 · Provenance integration** — VIPER. Bind checked results to the plan and exact occurrences. Publish and reload in a fresh process. Reject swapped roles with an equal scalar, a changed expression, stale owner or substituted checker. Recheck the existing 171 portable center scores.
- [ ] **PM-09 · Saved-fit reproduction** — BAMI. Pin the VIPER revision and both checker builds. Run the [three comparison rules](../contracts/portable-metrics.md#reference-and-comparison-rules) for all 51 pairs and 1,978 rows. Retain a keyed comparison report. Show that a duplicate replacing a missing row fails even when totals match.

## Commit tracking

Use the step ID in each implementing commit subject, for example `[PM-04] Prove the separation rewrite`. For a combined commit, use one `PairBlock: PM-04` style trailer per covered step. A step may span several commits or repositories. Preserve its ID when squashing. These labels live in Git history and require no release tags.

Check a box when its listed checks pass. Append the repository and linked commit SHA, the check result and any evidence link to that item. Reopen it if a later change invalidates the evidence. A documentation commit alone leaves implementation boxes open.

Use normal Git review and the checks above. Skip the formal gate runner, generated plans, receipts and per-step approval rounds. Keep the scientific data and acceptance records in private BAMI.
