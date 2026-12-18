# VIPER measurement policy for BAMI

Revision 2 · 2026-12-18 · Draft for review · execution_mode = "relaxed"

[Running checklist](../checklists/viper-measurements.md)

## Guarantee

A valid computation may run when VIPER lacks a verifier for it. A known contradiction, invalid input or broken trust check must fail. A verified paper claim needs independently replayable evidence for the specific scientific computation. This draft records future VIPER work while BAMI proceeds with independent Lean replay.

## Starting point

Reviewed BAMI be2854c plus the working tree Lean evaluator and VIPER e3d9d7b6. See the [public API](https://github.com/pvd232/viper/blob/e3d9d7b6/docs/reference/api.md#metrics-and-benchmarks), [declarations and execution](https://github.com/pvd232/viper/blob/e3d9d7b6/src/viper/metrics.py), [scalar compiler](https://github.com/pvd232/viper/blob/e3d9d7b6/src/viper/_rational_spec.py) and [publication verifier](https://github.com/pvd232/viper/blob/e3d9d7b6/src/viper/publication.py).

- The observation decorator declares a callable without a scientific specification. It supports computed measurements, accumulators and training history. The compiler can certify an eligible expression. That establishes arithmetic properties without proving a match to a named mathematical definition.
- A metric binds a scientific specification. Today a supported proof plan is required before stage evaluation. Unsupported declarations can fail before the default fallback policy runs.
- Logging records an existing scalar without invoking the function. Equal bits convey no additional evidence.
- BAMI uses observations for the historical restart calculation and center comparisons, and specified metrics for coverage, normalization and QC. The true-cosine evaluator currently runs independently. A standalone Lean result carries no VIPER publication receipt.

## Proposed API decision

Unify execution policy and keep scientific intent explicit. Use context.evaluate for computed results and log for values already computed. Keep a Lean definition mandatory for a scientific metric. The observation decorator earns a separate name only for specification-free monitoring, including stateful history. Its removal is an open design decision. Preserve those use cases if declarations are consolidated. Avoid asking researchers to select a decorator based on compiler coverage.

## Requirements

### VM-01 Separate intent from verification capability

A scientific metric must identify a valid pinned specification even if its implementation exceeds compiler coverage. An observation may omit a specification. Both use the same evaluation entry point, Result identity, stage accounting and capability decision. Logging records an observed scalar and never executes the function or upgrades its evidence. Preserve the existing accumulator lifecycle.

### VM-02 Allow unsupported computations by default

For both declaration types, a recognized capability gap with a valid runnable implementation permits exactly one native evaluation by default. Preserve the specified metric’s identity. Record native status and the unsupported reason. Strict evaluation with require_certified=True rejects before native execution or result issuance. Apply this decision during declaration, planning, stage entry and evaluation. A compile-only request reports capability without executing user code. A capability gap is an explicit outcome, never a catch-all exception.

### VM-03 Reject violations and broken evidence

Reject missing mandatory definitions, malformed or changed specifications, demonstrated nonconformance, invalid domains, mismatched selectors, missing required ancestry and failed evidence checks under either policy. Propagate execution and verifier faults. Never retry a failed proof as native execution. Distinguish a supported definition with an unsupported operation from a declaration VIPER cannot authenticate.

### VM-04 Preserve what each result establishes

Persist and restore declaration identity, specification fingerprint when present, occurrence, stage, status, reason, available operation location and input lineage. Distinguish arithmetic certification, verified specification correspondence and observed values. A logged or unsupported result cannot satisfy a certified dependency or a verified publication claim. Preserve training history and ordinary inspection. Reload, export and fresh-workspace replay must retain these distinctions.

### VM-05 Replay project-defined verification

Provide a generic way to bind a researcher-owned Lean definition and verification procedure without a VIPER release per experiment. Independently validate source and toolchain identity, input encoding, selection, ordered arguments, computation and output. For Python implementations require correspondence evidence or independent replay. A successful process exit or supplied digest alone is insufficient. Keep experiment-specific grouping in BAMI. True cosine is the first acceptance case.

### VM-06 Bind the displayed claim to the verified computation

Publication requires an authenticated successful stage occurrence with a verified specification and complete lineage. Bind the exact declared calculation, input panel, field and reduction to the intended claim. Reject substitutions even within one run. For verified intervals render a decimal only when valid inclusive endpoints produce identical text at the requested precision. Keep the bounds and receipt. Reject an unsupported exact-value request, ambiguous rendering or altered evidence. Preserve exact rational publication.

### VM-07 Admit project Lean definitions before evaluation

Treat unrestricted Lean source as untrusted from the first import. Initializers, macros and tactics can run during elaboration. Isolate that preparation from the trusted worker and experiment inputs. Export declarations as data. Validate the export before replay in a fresh environment rooted in VIPER’s pinned foundations. Keep project modules, plugins, build products and executables outside the trusted worker. A workflow requiring zero project code execution even during preparation must accept only inert declarations or a restricted language parsed by VIPER.

Apply these admission checks before issuing a typed `MetricHandle`. Each failure must identify the failed check and prevent registration and fallback.

| Check | Acceptance condition |
|---|---|
| AD-01 | Validate the export structure and allow only supported declaration kinds. Reject malformed records and attempts to redefine trusted names. |
| AD-02 | Match the entry point’s full signature to approved input and output encodings, including argument order. |
| AD-03 | Require pure computation throughout the executable dependency graph. Reject effects hidden behind helpers. |
| AD-04 | Require total computational definitions with kernel-checked termination. Reject partial or unsafe project implementations. |
| AD-05 | Resolve the complete dependency closure of types, bodies and proofs against the pinned base and validated declarations. Reject missing dependencies. |
| AD-06 | Audit transitive axioms against VIPER’s explicit allowlist. |
| AD-07 | Reject proof holes, including indirect uses of `sorryAx`. Check each submitted certification proof against the expected proposition. |
| AD-08 | Exclude project runtime replacements, foreign implementations, compiler hooks and initializers from trusted compilation and execution. |
| AD-09 | Replay all admitted declarations through the kernel in the clean environment. Reject any replay failure. |
| AD-10 | Bind admission to the entry point, validated closure, codecs, trusted base, toolchain and policy. Invalidate reuse when any binding changes. |
| AD-11 | Establish a runnable interpretation of the admitted definition before registering it for evaluation. |
| AD-12 | Bound export size, validation work and evaluation resources. Stop on exhaustion and report a failure without issuing a value. |

Kernel replay checks logical validity. Separate acceptance evidence must cover isolation, compilation and runtime behavior. See Lean’s [proof validation guidance](https://lean-lang.org/doc/reference/latest/ValidatingProofs/) and [kernel replay API](https://lean-lang.org/doc/api/Lean/Replay.html).

### VM-08 Evaluate admitted Lean definitions directly

Let researchers supply one executable Lean definition. Expose its signature and admission identity through a typed `MetricHandle`. Python supplies the ordered arguments through `context.evaluate()`. A second mathematical implementation in Python is optional.

VIPER compiles the admitted declarations under its own control. Use an optimized plan when its correspondence is established. For an unsupported optimization, the managed worker may evaluate the same admitted definition directly through Lean. Preserve stage restrictions. Compile-only requests inspect admitted metadata without elaborating source or invoking the metric.

Determine verification capability independently of optimization coverage. Apply VM-02 and VM-03 before execution. Record the evaluator, admission identity, input and output fingerprints, verification status and reason under VM-04. Direct execution trusts the compiler and alone grants no certification. VM-05 and VM-06 still govern independent verification and publication.

## Scope and decisions

This draft changes neither project runtime. Existing stage invocation rules and publication guarantees remain in force. No application-specific VIPER registration, automatic trust in user executables or relaxation of verified publication is authorized. Final decorator names and the mechanism for registering project verifiers remain open. Amend this document before changing guarantees. Keep requirement IDs stable and append dated decisions to the checklist.
