# Verified Entity Resolution for Diagnostic Metrics

## 1. Status

**All seven blocks passed review and are merged.** [VIPER #54](https://github.com/pvd232/viper/pull/54) integrated `7d54609` into `preview/0.7.6b2` at [`b54a7e5`](https://github.com/pvd232/viper/commit/b54a7e54f6245d237185b02705329009f7d573bc). [BAMI #7](https://github.com/pvd232/bami/pull/7) integrated `ed1bc66` into `manual/normalize-atlas` at [`484c1a0`](https://github.com/pvd232/bami/commit/484c1a0f442d8b22f7d58e04deaa6d63c74e688d). Both merge trees match the reviewed revisions.

The [installed comparison](https://github.com/pvd232/bami/blob/ad46ba5c1d91aa5bb7ed53f2ceb1b1a39af73ee9/README.md#verified-center-comparison) includes the local BLAS and portable cosine policies. [BAMI #10](https://github.com/pvd232/bami/pull/10) pins the merged [VIPER 0.7.6b5 development build](https://github.com/pvd232/viper/commit/530f34701ec74f22410120ba92fb415d94f57782), its archive digest and both [platform checker identities](https://github.com/pvd232/bami/blob/ad46ba5c1d91aa5bb7ed53f2ceb1b1a39af73ee9/src/bami/diagnostics/checker.py). Keep each artifact with its writing library version and checker.

[VIPER #62](https://github.com/pvd232/viper/pull/62) enables [reuse of verified observations](../evidence/entity-resolution/reuse/frontier/README.md#correctness-boundary) inside one explicit session. The [four Batch lemmas](https://github.com/pvd232/viper/blob/a713d15aa728b07bb90bee6e57d778d6c8acb34c/lean/Batch.lean) require equal typed observations, the same fixed inputs and checker, fresh envelopes and faithful byte round trips. Every occurrence still runs twice and retains its own authorization. Independent readers establish their own decision.

[VIPER #63](https://github.com/pvd232/viper/pull/63) implements [a verified compiler rewrite and parallel evaluation](../evidence/entity-resolution/reuse/frontier/first-request.md#two-changes-to-lean). `dot_eq_dotLoop` gives the same exact integer dot product. `checkRanges_eq` preserves the sequential verdict for every split. A new executable requires its own approved identity. Timing and concurrency remain experimental observations.

**Execution plan.** Authenticate the original fit and freeze the metric and assignment. Initialize independent measurement and verification workers. Preserve each actual entry and verify every binding before comparing scores. Reload the original field by its occurrence. Test full lookup coverage separately.

The [live checklist](../checklists/entity-resolution.md) maps the [six results](../checklists/entity-resolution.md#what-the-six-results-establish) to executable tests. [PairBlocks.lean](entity-resolution/PairBlocks.lean) proves the fit-specific entry guarantee against the [pinned D2 model](entity-resolution/D2.md).

| ID | Implementation obligation |
|---|---|
| <a id="er-01"></a><nobr><code>ER-01</code></nobr> | Resolve exactly the entity specified by the source and key. |
| <a id="er-02"></a><nobr><code>ER-02</code></nobr> | Use a typed artifact loader and framework-controlled selection. |
| <a id="er-03"></a><nobr><code>ER-03</code></nobr> | Scope a validated index to a fixed interpretation and immutable source. |
| <a id="er-04"></a><nobr><code>ER-04</code></nobr> | Validate the ordered gene IDs and preserve one exact, finite float32 weight per gene in a read-only snapshot. |
| <a id="er-05"></a><nobr><code>ER-05</code></nobr> | Require a complete signature and derive it from sufficient annotations. |
| <a id="er-06"></a><nobr><code>ER-06</code></nobr> | Retain each occurrence, its ordered role assignments and its origin. |
| <a id="er-07"></a><nobr><code>ER-07</code></nobr> | Keep failure separate from declared mathematical undefinedness. |
| <a id="er-08"></a><nobr><code>ER-08</code></nobr> | Verify bindings against the expected selection before comparison. |
| <a id="er-ac-01"></a><nobr><code>ER-AC-01</code></nobr> | Recover one diagnostic field and its exact measurement from the saved fit. |

## 2. Claim

For a verified fit and a declared pair of retained program IDs, VIPER accepts a numerical diagnostic field only when both executions resolve the expected programs in their declared roles and the recomputed cosine agrees under the frozen comparator.

$$
\rho_A(k)=\operatorname{Some}(v)\quad\Longleftrightarrow\quad R_A(k,v).
$$

Here $A$ fixes the available artifact and its interpretation, $k$ is the requested key, $v$ is the observable value, $\rho_A$ is the lookup, and $R_A$ is the source relation. The relation selects the unique row whose stored ID equals $k$, with its original ordered gene IDs and unscaled weights. An absent key has no value. A malformed source fails admission.

[Resolution.lean](entity-resolution/Resolution.lean) proves that this equivalence captures soundness, completeness and uniqueness. For a row $j$ and an index $I$, the certificate $I(k)=\operatorname{Some}(j)\iff\mathrm{ids}[j]=k$ establishes which row to select. The theorem `projection_correct` uses the same `view` on both sides. A function that reverses the weights could satisfy that theorem for its own view.

For BAMI, define the expected value independently from the decoded arrays. A row witness $j$ for key $k$ must satisfy `retained_cluster_ids[j] == k`. The observed program must reproduce `gene_ids` in order and every float32 bit of `programs[j, :]`. Check those fields directly against the source. A successful check for two requested keys establishes those selections. Certifying a lookup for every key also requires coverage of the entire supported domain and correct absence outside it.

The separate Lean checker proves the decoded row and gene order in `Profiles.ControlFit.exact_source`. The delivery model describes parameter entry in `Delivery.Call.entry_iff`. The reviewed design calls for each worker to check the ordered arguments against the independent request and the signature’s joint rules, then call the pinned function with the same tuple. The merged opt-in worker implements this path. Faithful decoding, actual selection history and stable Python objects through entry remain runtime obligations.

### Portable numerical acceptance

For a frozen source and ordered pair, define the expected score from the exact binary32 coordinates. With either norm zero, accept only `zero_norm`. Otherwise require the nearest binary64 word to the exact cosine, with even ties and positive zero for exact orthogonality. The [proofs and trials](../evidence/entity-resolution/reuse/production/README.md) connect row admission, numerical uniqueness and reuse to this policy.

Under `portable_cosine`, the verifier checks both proposed words against the bound source before publishing any observation. A fresh reload re-establishes that judgment. Reuse inside a session requires an accepted decision for the same plan, executable observation, ordered bindings, witnesses, outcome tags and words. Each occurrence still needs its own authorization and delivery evidence. A changed result must face the checker again. The earlier local comparator remains a separate claim.

For another metric, prove uniqueness for exact reuse, or prove coverage and preservation for the proposed comparison using [MetricReuse.comparison_iff](../evidence/entity-resolution/reuse/production/MetricReuse.lean). Prove existence for the supported domain separately. Reject two mutually consistent wrong results whenever the policy claims source-derived accuracy.

## Baseline before this change

The current [BAMI diagnostic](../src/bami/diagnostics/control_programs.py) selects rows itself. The saved report describes stability within a cluster. This contract adds a comparison **between two retained centers**. The first missing connection is from a pinned artifact to an independently checkable local key and selected row. The [VIPER output declaration](https://github.com/pvd232/viper/blob/b127d38ced6b1a97824ce7a1094bd2cf4e0a24f2/src/viper/outputs.py#L16-L53) permits any loader return value. Its [ordinary validation path](https://github.com/pvd232/viper/blob/b127d38ced6b1a97824ce7a1094bd2cf4e0a24f2/src/viper/artifact_loaders.py#L163-L178) records loadability.

**Original path** for requesting IDs 13 and 15.

```mermaid
flowchart TD
  F["Verified fit"] -->|arrays| D["BAMI diagnostic"]
  P["Control panel"] -->|gene labels| D
  D -->|within-cluster statistics| C["Stability CSV"]
  F -->|file references| W["VIPER metric worker"]
  W -->|scalar| M["Measurement without role bindings"]
```

**Proposed selection** under ER-01 through ER-05.

```mermaid
flowchart TD
  F["Verified fit"] -->|named arrays| L["Proposed typed loader"]
  K["Frozen field declaration"] -->|key and axes| I["Proposed validated index"]
  L -->|aligned rows| I
  I -->|program views| S["Proposed selection"]
  B["Expected left and right keys"] -->|13 and 15| S
```

**Integrated verification** under ER-06 through ER-AC-01. Each worker starts with the original source and expected roles.

```mermaid
flowchart TD
  F["Fit and frozen interpretation"] -->|verified bytes| P["Production selection"]
  F -->|verified bytes| R["Independent selection"]
  B["Declared pair"] -->|expected roles| V["Proposed binding verifier"]
  P -->|observed roles| V
  R -->|observed roles| V
  V -->|agreement| C["Outcome and numerical checks"]
  V -->|mismatch| X["Reject before comparison"]
  C -->|accepted occurrence| D["Diagnostic field"]
```

## 3. Models

The producer supplies a fit. The diagnostic names the ordered pair. Each worker loads a validated bank and emits the binding it actually used. The verifier rebuilds the expected pair from the declaration. Names below identify proposed fields where the baseline lacks them.

| Model | Data and responsibility |
|---|---|
| BAMI `GeneProgram` | A frozen dataclass with `gene_ids: tuple[str, ...]` and `weights: NDArray[np.float32]`. For $n$ genes, one row has shape `(n,)`. Preserve order and scale in an independent snapshot backed by immutable bytes. VIPER keeps the source and key in the binding. |
| BAMI `GeneProgramBank` | For $K$ retained programs and $n$ genes, read `retained_cluster_ids: int32[K]`, `programs: float32[K,n]` and `gene_ids: str[n]` from the [fit writer](../src/bami/data/control_programs.py). Validate distinct IDs, finite values and both axes. The decoder returns named columns. VIPER selects the row. |
| VIPER `OutputSpec` | Retain `loader: CallableRef`. Freeze the returned type, key column, row fields, shared fields and decoder dependencies with the consuming plan. Use the producer evidence already stored for this artifact. |
| VIPER `MetricSpec` | Require `signature` with ordered names, role types and result representation. For the proposed `cosine_similarity(left: GeneProgram, right: GeneProgram) -> float`, derive two roles from the annotated function. Freeze the zero-norm rule and comparator. |
| VIPER `Observation.binding` | For each ordered role store the originating producer reference, named output, file identity, frozen interpretation identity and typed local key. Encode references using VIPER's existing canonical serialization. Use the original producer through reuse. |
| VIPER `Observation` and `Execution` | Carry an ordinal identifying the occurrence within the stage and metric, plus `binding` or its immutable reference. Both receipts commit their actual assignments. Preserve run, attempt, stage, metric, implementation and configuration. |
| BAMI comparison field | The ordered pair keys the comparison. A measured field holds the scalar and exact occurrence locator. An undefined field holds the declared reason. Keep `mean_cosine` for restart consistency. |

At construction, reject a bare string before converting the axis to a tuple. Require at least one ID. Check that every element is a nonempty string before checking uniqueness so an unhashable element raises the same `ValueError` as other invalid IDs. A zero vector is a valid program. The metric owns the zero-norm rule.

## 4. Execution

1. Read the saved [fit declaration](../src/bami/pipeline.py). Supply its immutable producer reference as an input to a fresh diagnostic. Freeze the typed interpretation on the consumer for the existing NPZ, whose original output lacks a typed loader. Preserve the historical producer unchanged.
2. Decode the declared arrays from verified bytes with object deserialization disabled. Validate the ID column before constructing a mapping so duplicate IDs cannot disappear. Verify the index in both directions against the source. Reuse only within a worker and immutable interpretation. Rebuild on each independent execution.
3. Derive expected roles from the diagnostic key. Resolve each key against the original columns. Construct the value from the matching row, even if another row has identical weights. Keep the original gene order. Fail an absent key or changed axis before numerical evaluation.
4. On finite aligned nonzero vectors, use the declared profile. The local implementation promotes to float64 and computes a normalized dot product. The portable implementation uses exact integer products and rounds once. An exact zero norm takes the declared `zero_norm` branch. Keep resolution, I/O, arithmetic and validation failures distinct.
5. Check both executions against the independently derived expected binding, then their outcome tags, then the numerical comparator when applicable. Link the field to the single accepted occurrence. Fail duplicate or missing evidence.

## 5. Persisted evidence

The opt-in [diagnostic API](https://github.com/pvd2112/viper/blob/7d546095e418ac765025c75db227572f5229ac87/src/viper/diagnostics.py) keeps the measurement, verification and field projection together under one content identity. The existing context worker retains its original schema. See the [proof and parity checklist](../checklists/entity-resolution.md#reuse-and-parity).

| Record | Contents and verification |
|---|---|
| Original publication inventory and attempt | [Recovery](https://github.com/pvd232/bami/blob/ed1bc66fa45e171ecc5710ce971142383042ff53/src/bami/diagnostics/saved_fit.py) authenticates the producer, snapshot, named output and exact bytes. |
| `plan.json` | The source, interpretation, inventory identity, metric declaration, calls, runtime, checker pin and comparison policy are frozen before scoring. |
| `attempts/<attempt>/<stage>/authorization.json` | The parent reserves the origin and two separate execution identities before entry. A crash can leave an indeterminate attempt. A retry needs a fresh origin. |
| `attempts/<attempt>/<stage>/observations.json` | Every field addresses its own production execution and ordinal. Both batches retain ordered role, key and row witnesses with the original producer. |
| `reference.json` | A trusted caller retains the original content identity and authorization independently. Reuse reloads and checks the original record. `select("center_cosine")` follows the exact field rather than searching by score. |

## 6. Verification

| Rule | Executable condition |
|---|---|
| <nobr><code>ER-VR-04</code></nobr> | Preserve order and exact bits after source mutation. Reject writes, malformed gene IDs, misaligned weights and nonfinite values. Accept zero vectors. |
| <nobr><code>ER-VR-02</code></nobr> | A sparse, permuted bank preserves identity and alignment. Reject incompatible shapes and dtypes. |
| <nobr><code>ER-VR-01</code></nobr> | Prove each key selects exactly its source row. A mislabeled or repeated ID fails. |
| <nobr><code>ER-VR-03</code></nobr> | Count index construction and reject cross-source or stale reuse. |
| <nobr><code>ER-VR-05</code></nobr> | Check roles and result type at definition and reload. Fail incomplete signatures. |
| <nobr><code>ER-VR-06</code></nobr> | Two equal scores with different pairs retain two addresses. Fail ambiguous evidence. |
| <nobr><code>ER-VR-07</code></nobr> | Exactly one declared reason permits undefinedness. Fail a missing or contradictory result. |
| <nobr><code>ER-VR-08</code></nobr> | A substituted participant in either or both workers yields zero comparator calls. |
| <nobr><code>ER-VR-AC-01</code></nobr> | Reload the saved pair through the diagnostic field and reject a foreign occurrence. |

The [package](entity-resolution.toml) defines the rejection predicates. The [executed checklist](../checklists/entity-resolution.md#executed-review) identifies both tested revisions, the numerical policy and the original runs. The researcher approved both revisions before integration.

## 7. Propagation

| Surface | Required change |
|---|---|
| BAMI fit and diagnostic | Keep the writer, source run and stability CSV. Add a typed reading path for center comparisons. |
| VIPER authoring and frozen plan | Extend loader contracts and signature validation together. Migrate declarations, examples, docs, fixtures and schemas in the owning change. Retire optional or ambiguous metric signatures. |
| VIPER worker and receipts | Carry the expected selector and actual binding separately. Share selection code across workers, with independent reads and index construction. |
| Verification, reuse and catalog | Replace the [one-measurement assumption](https://github.com/pvd232/viper/blob/b127d38ced6b1a97824ce7a1094bd2cf4e0a24f2/src/viper/_verification/metrics.py#L188-L211) in collection, addressing, reloading, comparison and reuse. Keep original producer evidence through remapping. |
| Diagnostic and journal | A field must cite its verified occurrence. The journal consumes that evidence. Preserve distinct restart, separation and reconstruction meanings. |

Version changed persisted records explicitly. Reject incompatible evidence. Exclude compatibility shims, a dedicated resolution stage, public resolver decorators, compulsory entity inheritance and per-program Merkle trees.

## 8. Acceptance case

### Success

Use [the captured inventory and reference result](../evidence/entity-resolution/ER-PB-01/fit-check.json) for run `01M9T4BSFRVMK5YZMV0935DDT6`, attempt 1. Recover the producer `fit_control_programs` and its output `control_programs`. Rows 7 and 8, zero-based, represent **IDs 13 and 15** on the original 2,000-gene axis. The portable candidate must return **0.8998083548180013** exactly. For the historical acceptance case, the independently computed Mac float64 cosine is **0.8998083548180011**. Allow absolute error at most $10^{-12}$ and zero relative tolerance. Require one linked occurrence, the exact pair and verification evidence after reopening the result. The [study summary](../reports/control-programs-2026-12-14/README.md) rounds this statistic to 0.900.

### Rejection

Request left 13 and right 15, reverse both worker bindings, and preserve the scalar. Symmetry preserves the score. At <nobr><code>ER-VR-08</code></nobr>, resolve the expected assignment from the frozen diagnostic declaration. Raise `VerificationError` matching `binding` before the comparator runs. Also reject the distinct substitution of 12 for 7 in the synthetic bank with rows 19 = (5,0,0), 7 = (3,4,0), 12 = (3,0,4). Both cosines equal 0.6. ID 12 belongs to this synthetic example alone.

## 9. From source to entry

For an admitted table with shared axis $G$ and rows $T$, the independent relation is $R(k,(g,w)) \iff g=G \land (k,B(w))\in T$. The row certificate strengthens membership to $T[i]=(k,B(w))$. The checker reads the source directly. A function that always returns zeros can satisfy the original `projection_correct` statement when both sides use that function. [The executable counterexample](entity-resolution/PairBlocks.lean) rejects its zero substitution for a nonzero row.

Use the compiled Lean checker for the decision. Python decodes the authenticated bytes and supplies the actual observations and witnesses. [The typed bridge](entity-resolution/Bridge.lean) requires faithful correspondence of the decoded scopes, request, values and witnesses. [The specialized entry theorem](entity-resolution/PairBlocks.lean) combines `entry_iff` with `batch_source`. It establishes exact row contents at modeled entry. Prove the Python handoff with a probe that observes order, object identity and stable contents inside the callable.

A two-key batch establishes those two selections. [Complete coverage](entity-resolution/Artifact/Coverage.lean) is necessary and sufficient for the lookup reconstructed from checked observations on an exact source domain. It gives no guarantee for another implementation on unobserved keys. [The comparison rule](entity-resolution/D2.md#5-keep-delivery-distinct-from-accepting-a-measurement) separately checks execution identity, ownership, eligibility and the numerical result.

## 10. Master checklist

The [master checklist](../checklists/entity-resolution.md) coordinates both repositories. The [workspace](../checklists/entity-resolution.toml) registers one contract and places each requirement once.

## 11. Contract-owned PairBlocks

The [ER-PB-01 plan](../plans/entity-resolution/ER-PB-01/plan.toml) binds the VM’s [staged changes](../plans/entity-resolution/ER-PB-01/candidate.diff) to the contract, baseline and five checks. The review covers the module rename, the immutable program value and its tests. Source selection and metric delivery belong to later blocks.

The [superseded plan](../evidence/entity-resolution/ER-PB-01/candidate-35b0a376/plan.toml), [diff](../evidence/entity-resolution/ER-PB-01/candidate-35b0a376/candidate.diff) and [local check](../evidence/entity-resolution/ER-PB-01/local-gate-35b0a376.json) describe only [candidate 3273657](https://github.com/pvd232/bami/commit/3273657031f2685e02849feba039da47bbebc830). Its results carry no approval or test credit for the new module.

For current status see the [implementation checklist](../checklists/entity-resolution.md#coverage-and-current-evidence). The [archived review record](https://github.com/pvd232/bami/blob/583b0283853d526f85b05eec0faae5fbad505c0c/contracts/entity-resolution.md#11-contract-owned-pairblocks) preserves the prior controller output and receipt links.

<details>
<summary>Historical snapshot before the merge of VIPER #53</summary>

<!-- contract-protocol:generated:start -->
**In progress.** [Jump to current PairBlock](#er-pb-03)

**Checklist:** [From a saved BAMI fit to a verified diagnostic](../checklists/entity-resolution.md)

### PairBlocks

<a id="er-pb-01"></a>

#### <nobr><code>ER-PB-01</code></nobr>

**Status:** complete

**Requirement contribution:** Define GeneProgram in src/bami/programs.py. Validate the ordered gene IDs and preserve one finite, unscaled float32 weight per gene in an independent read-only snapshot.

**Review handoff**

**What changed**

- Replace the preliminary program.py with programs.py and preserve the original gene order and exact finite float32 weights.
- Exercise input validation, source mutation, read-only storage, metadata isolation, signed zero and all-zero vectors in 21 cases.

**Plan deviations:** The VM baseline already contains a preliminary singular module. Remove that module as part of the agreed move to programs.py. VIPER retains source identity and selection evidence.

**Start review:** [Open tested GitHub comparison](https://github.com/pvd232/bami/compare/43cc95ba7997d4a9e5b4836b8a94949f8daadf31...b283341da9b15074680e16c0060c1a81dad89367)

**Review these files**

- [Complete staged diff](../plans/entity-resolution/ER-PB-01/candidate.diff)
- [GeneProgram implementation](../plans/entity-resolution/ER-PB-01/add/src/bami/programs.py)
- [Input validation, snapshot isolation and zero-vector tests](../plans/entity-resolution/ER-PB-01/add/tests/programs/gene_program_cases.py)

**Evidence:** [Passing gate receipt](../evidence/entity-resolution/ER-PB-01/gate-4eaa0110.json)

**Decision:** <nobr><code>ER-PB-01</code></nobr> is complete; no further decision is required.

<details>
<summary>Implementation details</summary>

**Plan:** [plan.toml](../plans/entity-resolution/ER-PB-01/plan.toml)

**Candidate files:** [src/bami/programs.py](../plans/entity-resolution/ER-PB-01/add/src/bami/programs.py) · [tests/programs/test_gene_program.py](../plans/entity-resolution/ER-PB-01/add/tests/programs/gene_program_cases.py)

**Implementation roots:** [src/bami/programs.py](../src/bami/programs.py) · [src/bami/__init__.py](../src/bami/__init__.py) · [pyproject.toml](../pyproject.toml)

**Test roots:** [tests/programs](../tests/programs)

**Dependencies:** None

**Gate steps:**

```bash
# typecheck
(cd . && pyrefly check --python-interpreter-path /Users/machina/Developer/bami/.venv/bin/python src/bami/programs.py tests/programs)
# test
(cd . && python -m pytest -q -p no:cacheprovider -o pythonpath=src tests/programs)
# documentation
(cd . && python -c 'import ast
from pathlib import Path
from sys import argv
for root in argv[1:]:
    path = Path(root)
    files = [path] if path.is_file() and path.suffix == '"'"'.py'"'"' else sorted(path.rglob('"'"'*.py'"'"'))
    if not files:
        raise SystemExit('"'"'No source files in '"'"' + root)
    for path in files:
        tree = ast.parse(path.read_text(), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                if not (ast.get_docstring(node) or '"'"''"'"').strip():
                    raise SystemExit(f'"'"'{path} lacks documentation for {getattr(node, "name", "module")}'"'"')
            if isinstance(node, ast.ClassDef):
                for f in node.body:
                    if not isinstance(f, ast.AnnAssign) or not isinstance(f.target, ast.Name):
                        continue
                    if f.target.id.startswith('"'"'_'"'"'):
                        continue
                    if not isinstance(f.value, ast.Call) or not any(k.arg in ('"'"'doc'"'"', '"'"'description'"'"') and isinstance(k.value, ast.Constant) and isinstance(k.value.value, str) and k.value.value.strip() for k in f.value.keywords):
                        raise SystemExit(f'"'"'{path} lacks documentation for {node.name}.{f.target.id}'"'"')
        print(path)' src/bami/programs.py tests/programs)
# lint
(cd . && ruff format --check src/bami/programs.py tests/programs)
# lint
(cd . && ruff check src/bami/programs.py tests/programs)
```

</details>

<a id="er-pb-02"></a>

#### <nobr><code>ER-PB-02</code></nobr>

**Status:** complete

**Requirement contribution:** Decode GeneProgramBank beside GeneProgram in src/bami/programs.py. Preserve the original key, row and shared gene order required by Profiles.ControlFit.admit_iff.

**Review handoff**

**What changed**

- Decode the three named NPZ fields into GeneProgramBank and preserve the ordered keys, gene axis and binary32 weights in immutable storage.
- Exercise ER-VR-02 with a sparse permuted bank, invalid axes, nonfinite rows, duplicate keys, both signs of zero and mutation isolation. Retain all ER-VR-04 tests.

**Plan deviations:** Profiles.ControlFit.admit_iff assumes faithful decoding. This block checks that premise. VIPER owns the lookup, row witnesses and key coverage in the subsequent blocks.

**Start review:** [Open tested GitHub comparison](https://github.com/pvd232/bami/compare/007e9bb5ad6a2d0c48bbf5f94ceebaef7c0cf7d0...67ea3c2d78a08c0ad16820472feff5ee6e658d3e)

**Review these files**

- [Complete staged diff](../plans/entity-resolution/ER-PB-02/candidate.diff)
- [GeneProgramBank and typed NPZ loader](../plans/entity-resolution/ER-PB-02/replace/src/bami/programs.py)
- [Bank decoding and admission tests](../plans/entity-resolution/ER-PB-02/add/tests/programs/bank_cases.py)

**Evidence:** [Passing gate receipt](../evidence/entity-resolution/ER-PB-02/gate-9acf540a.json)

**Decision:** <nobr><code>ER-PB-02</code></nobr> is complete; no further decision is required.

<details>
<summary>Implementation details</summary>

**Plan:** [plan.toml](../plans/entity-resolution/ER-PB-02/plan.toml)

**Candidate files:** [src/bami/programs.py](../plans/entity-resolution/ER-PB-02/replace/src/bami/programs.py) · [tests/programs/test_bank.py](../plans/entity-resolution/ER-PB-02/add/tests/programs/bank_cases.py)

**Implementation roots:** [src/bami/programs.py](../src/bami/programs.py) · [src/bami/__init__.py](../src/bami/__init__.py) · [pyproject.toml](../pyproject.toml)

**Test roots:** [tests/programs](../tests/programs)

**Dependencies:** <nobr><code>ER-PB-01</code></nobr>

**Gate steps:**

```bash
# typecheck
(cd . && pyrefly check --python-interpreter-path /Users/machina/Developer/bami/.venv/bin/python src/bami/programs.py tests/programs)
# test
(cd . && python -m pytest -q -p no:cacheprovider -o pythonpath=src tests/programs)
# documentation
(cd . && python -c 'import ast
from pathlib import Path
from sys import argv
for root in argv[1:]:
    path = Path(root)
    files = [path] if path.is_file() and path.suffix == '"'"'.py'"'"' else sorted(path.rglob('"'"'*.py'"'"'))
    if not files:
        raise SystemExit('"'"'No source files in '"'"' + root)
    for path in files:
        tree = ast.parse(path.read_text(), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                if not (ast.get_docstring(node) or '"'"''"'"').strip():
                    raise SystemExit(f'"'"'{path} lacks documentation for {getattr(node, "name", "module")}'"'"')
            if isinstance(node, ast.ClassDef):
                for f in node.body:
                    if not isinstance(f, ast.AnnAssign) or not isinstance(f.target, ast.Name):
                        continue
                    if f.target.id.startswith('"'"'_'"'"'):
                        continue
                    if not isinstance(f.value, ast.Call) or not any(k.arg in ('"'"'doc'"'"', '"'"'description'"'"') and isinstance(k.value, ast.Constant) and isinstance(k.value.value, str) and k.value.value.strip() for k in f.value.keywords):
                        raise SystemExit(f'"'"'{path} lacks documentation for {node.name}.{f.target.id}'"'"')
        print(path)' src/bami/programs.py tests/programs)
# lint
(cd . && ruff format --check src/bami/programs.py tests/programs)
# lint
(cd . && ruff check src/bami/programs.py tests/programs)
```

</details>

<a id="er-pb-03"></a>

#### <nobr><code>ER-PB-03</code></nobr>

**Status:** review

**Requirement contribution:** Use the compiled Lean checker for source-relative row witnesses under Artifact.Table.verify_iff and Profiles.ControlFit.exact_source. Scope index reuse to each immutable interpretation. Require Artifact.Checker.covers_iff_contract for a complete collected lookup.

**Review handoff**

**What changed**

- Declare an entity profile on file outputs and resolve each requested key from an immutable, worker-local index.
- Verify ordered roles, source identity, gene order, row witnesses and exact binary32 words against the original artifact with the compiled Lean checker.
- Exercise false absence, incomplete coverage, stale scope, malformed replies and mismatched observations in Python, and replay the Lean proofs.

**Plan deviations:** ER-01 and ER-03 cover verified resolution. The signature and delivery checks remain in ER-PB-04 and ER-PB-05. The checker and its test build use VIPER’s spawn-safe launcher. The integration job installs Elan for the pinned Lean toolchain.

**Start review:** [Open tested GitHub comparison](https://github.com/pvd2112/viper/compare/b127d38ced6b1a97824ce7a1094bd2cf4e0a24f2...c7b0a96f0391511ad311500152ae2f1dd1344724)

**Review these files**

- [Complete tested diff](../plans/entity-resolution/ER-PB-03/candidate.diff)
- [Worker index and metric inputs](../../viper/src/viper/_entity_resolution.py)
- [Compiled checker adapter](../../viper/src/viper/_entity_probe.py)
- [Source admission and exact source theorem](../../viper/lean/Profiles/ControlFit.lean)
- [Positive, absence and complete coverage tests](../../viper/tests/test_entity_resolution.py)

**Evidence:** [Passing gate receipt](../evidence/entity-resolution/ER-PB-03/gate-50fe8834.json)

**Decision:** Approve <nobr><code>ER-PB-03</code></nobr>, or return it with findings.

<details>
<summary>Implementation details</summary>

**Plan:** [plan.toml](../plans/entity-resolution/ER-PB-03/plan.toml)

**Retained patch:** [candidate.diff](../plans/entity-resolution/ER-PB-03/candidate.diff)

**Implementation roots:** [src](../../viper/src) · [pyproject.toml](../../viper/pyproject.toml) · [examples](../../viper/examples) · [lean](../../viper/lean) · [README.md](../../viper/README.md) · [tools](../../viper/tools) · [setup.py](../../viper/setup.py) · [uv.lock](../../viper/uv.lock) · [docs](../../viper/docs) · [CHANGELOG.md](../../viper/CHANGELOG.md) · [Makefile](../../viper/Makefile) · [CONTRIBUTING.md](../../viper/CONTRIBUTING.md) · [.github/workflows/ci.yml](../../viper/.github/workflows/ci.yml)

**Test roots:** [tests](../../viper/tests)

**Dependencies:** <nobr><code>ER-PB-02</code></nobr>

**Gate steps:**

```bash
# typecheck
(cd . && pyrefly check --python-interpreter-path /Users/machina/Documents/ChatGPT/Bami/viper/.venv/bin/python src/viper/_entity_probe.py src/viper/_entity_resolution.py src/viper/authoring.py src/viper/outputs.py tests/conftest.py tests/test_entity_resolution.py)
# test
(cd . && python -c 'import os, subprocess, sys
os.environ["PATH"] = "/Users/machina/.elan/toolchains/leanprover--lean4---v4.28.0/bin:/usr/bin:/bin:" + os.environ["PATH"]
subprocess.run([sys.executable, *sys.argv[1:]], check=True)
subprocess.run(["lake", "env", "leanchecker", "-v", "Resolution", "Artifact", "Profiles.ControlFit", "Wire", "WireProof", "Probe"], cwd="lean", check=True)' -m pytest -q -p no:cacheprovider -o pythonpath=src tests/test_entity_resolution.py)
# test
(cd . && python -m pytest -q -p no:cacheprovider -o pythonpath=src tests/test_output_paths.py tests/test_output_contract.py)
# test
(cd . && python -m pytest -q -p no:cacheprovider -o pythonpath=src tests/test_artifact_validation.py tests/test_authoring.py)
# test
(cd . && python -m pytest -q -p no:cacheprovider -o pythonpath=src tests/test_process_startup.py::test_repository_launch_sites_use_spawn_safe_subprocess tests/test_documentation.py::test_every_executable_document_fence_has_an_execution_test 'tests/test_documentation_shell.py::test_validation_boundaries_dispatch_owned_gates_and_expand_build_outputs[CONTRIBUTING.md-2]')
# documentation
(cd . && python -c 'import ast, sys
from pathlib import Path
for f in sys.argv[1:]:
    tree = ast.parse(Path(f).read_text())
    missing = [node.lineno for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not ast.get_docstring(node)]
    if missing or not ast.get_docstring(tree):
        raise SystemExit(f"{f} requires documentation at {missing}")
print("Module, class and function documentation present")' src/viper/_entity_probe.py src/viper/_entity_resolution.py src/viper/outputs.py tests/conftest.py tests/test_entity_resolution.py)
# lint
(cd . && ruff format --check src/viper/_entity_probe.py src/viper/_entity_resolution.py src/viper/authoring.py src/viper/outputs.py tests/conftest.py tests/test_entity_resolution.py)
# lint
(cd . && ruff check src/viper/_entity_probe.py src/viper/_entity_resolution.py src/viper/authoring.py src/viper/outputs.py tests/conftest.py tests/test_entity_resolution.py)
```

</details>

<a id="er-pb-04"></a>

#### <nobr><code>ER-PB-04</code></nobr>

**Status:** waiting

**Requirement contribution:** Freeze ordered roles, types and the joint rule for Delivery.Call.Eligible. Check the actual callable and reject ambiguous signatures.

**Plan:** None

**Current receipt:** None

**Dependencies:** <nobr><code>ER-PB-03</code></nobr>

**Next action:** Wait for the declared dependencies.

<a id="er-pb-05"></a>

#### <nobr><code>ER-PB-05</code></nobr>

**Status:** waiting

**Requirement contribution:** Use Delivery.Call.entry_iff_wire to check one private ordered tuple and call the metric with those same objects. Retain each bound occurrence and its original evidence.

**Plan:** None

**Current receipt:** None

**Dependencies:** <nobr><code>ER-PB-04</code></nobr>

**Next action:** Wait for the declared dependencies.

<a id="er-pb-06"></a>

#### <nobr><code>ER-PB-06</code></nobr>

**Status:** waiting

**Requirement contribution:** Establish the premises of Artifact.Checker.agree independently for both executions. Verify occurrence ownership and outcome eligibility before numerical comparison.

**Plan:** None

**Current receipt:** None

**Dependencies:** <nobr><code>ER-PB-05</code></nobr>

**Next action:** Wait for the declared dependencies.

<a id="er-pb-07"></a>

#### <nobr><code>ER-PB-07</code></nobr>

**Status:** waiting

**Requirement contribution:** Exercise Bami.entry_exact_source on the saved pair, verify coverage separately, then reload the exact diagnostic occurrence and compare with the reference.

**Plan:** None

**Current receipt:** None

**Dependencies:** <nobr><code>ER-PB-06</code></nobr>

**Next action:** Wait for the declared dependencies.


### Requirements

| Requirement | Claim | Progress | Verifiers | PairBlocks |
|---|---|---|---|---|
| <nobr><code>ER-01</code></nobr> | For a fixed verified source and interpretation, return a view exactly when the source relation specifies it. Reject ambiguous or absent keys, substituted rows and selectors from another source. | in_progress | <nobr><code>ER-VR-01</code></nobr> | <nobr><code>ER-PB-03</code></nobr> |
| <nobr><code>ER-02</code></nobr> | Declare typed loading from verified NPZ fields. Bind retained_cluster_ids to rows of programs and share gene_ids in stored column order. Keep the original producer and named output. | complete | <nobr><code>ER-VR-02</code></nobr> | <nobr><code>ER-PB-02</code></nobr> |
| <nobr><code>ER-03</code></nobr> | Reuse the validated index only within one worker and immutable materialization under the same source, decoder and field declaration. Preserve producer evidence independently of byte identity. | in_progress | <nobr><code>ER-VR-03</code></nobr> | <nobr><code>ER-PB-03</code></nobr> |
| <nobr><code>ER-04</code></nobr> | GeneProgram stores a nonempty ordered tuple of unique, nonempty string IDs and an independent, read-only float32 vector of shape (n,) for n genes. Reject a bare string as the axis. Preserve each finite weight exactly, including zero. The metric decides whether a zero vector is admissible. | complete | <nobr><code>ER-VR-04</code></nobr> | <nobr><code>ER-PB-01</code></nobr> |
| <nobr><code>ER-05</code></nobr> | Require one complete signature for every metric. Derive the ordered roles and return representation for a fully annotated function. Reject unresolved or ambiguous roles while freezing the plan. | planned | <nobr><code>ER-VR-05</code></nobr> | <nobr><code>ER-PB-04</code></nobr> |
| <nobr><code>ER-06</code></nobr> | Persist each ordered role binding and its originating evidence with the measurement and both worker receipts. Distinguish separate invocations of the same metric within one stage. | planned | <nobr><code>ER-VR-06</code></nobr> | <nobr><code>ER-PB-05</code></nobr> |
| <nobr><code>ER-07</code></nobr> | Keep resolution and execution failures separate from mathematical undefinedness. For aligned finite centers a zero norm alone selects the declared zero_norm reason. | planned | <nobr><code>ER-VR-07</code></nobr> | <nobr><code>ER-PB-06</code></nobr> |
| <nobr><code>ER-08</code></nobr> | Reconstruct the expected binding from the diagnostic declaration and original source. Require both worker bindings to match that expectation before applying the frozen numerical comparator. | planned | <nobr><code>ER-VR-08</code></nobr> | <nobr><code>ER-PB-06</code></nobr> |
| <nobr><code>ER-AC-01</code></nobr> | Expose cosine_similarity for retained centers through one typed diagnostic field on a saved fit. Reload the field and follow its evidence to both inputs without repeating fitting. | planned | <nobr><code>ER-VR-AC-01</code></nobr> | <nobr><code>ER-PB-07</code></nobr> |

### Verification rules

| Rule | Requirements | Acceptance conditions | Success case | Rejection cases |
|---|---|---|---|---|
| <nobr><code>ER-VR-01</code></nobr> | <nobr><code>ER-01</code></nobr> | Resolve each admitted key to the sole matching row and shared coordinates. A missing key yields no value and stops the requested invocation.<br>The framework selector raises a resolution error derived from ValueError matching entity resolution for missing keys, duplicates including identical rows, a wrong row under the right label, or a foreign source.<br>Use ViperResolution.contract_iff and ViperResolution.rows_unique with IndexOK in both directions. For each supplied witness use the compiled Lean checker for Artifact.Table.verify_iff and Profiles.ControlFit.exact_source. Compare with the original decoded arrays independently of the view. Reject zero substitution, reordered genes, a changed bit, a wrong row and false absence.<br>Artifact.Checker.covers_iff_contract applies only to the collected lookup. Two checked hits establish two hits. A full claim must check every source key, reconstruct the collected function and demonstrate rejection of incomplete coverage. | [test_resolve_unique_row](../../viper/tests/test_entity_resolution.py) | [test_reject_false_selection](../../viper/tests/test_entity_resolution.py) |
| <nobr><code>ER-VR-02</code></nobr> | <nobr><code>ER-02</code></nobr> | Read a sparse, deliberately permuted ID vector. Match every row and the shared ordered panel to the original named arrays without normalization or casts.<br>Reject missing fields, wrong array types and either axis mismatch at the bank decoder with ValueError matching control program schema before constructing an index.<br>Lean Profiles.ControlFit.validate_iff and Profiles.ControlFit.admit_iff apply after faithful NPZ decoding. Compare the entire ordered Unicode axis, int32 keys and every binary32 word against the authenticated source. Reject empty banks, empty or duplicate gene IDs, negative IDs, duplicate keys even with equal rows, or a nonfinite word in an unrequested row. Exercise both signs of zero. | [test_decode_sparse_bank](../tests/programs/test_bank.py) | [test_reject_misaligned_bank](../tests/programs/test_bank.py) |
| <nobr><code>ER-VR-03</code></nobr> | <nobr><code>ER-03</code></nobr> | Count one validation for repeated keys in one worker. A separate worker constructs an independent index and a second producer retains its own reference.<br>A changed source, interpretation or mutable buffer must miss the cache. A forced mismatched entry raises ValueError matching stale entity index before lookup.<br>Bind reuse to the same admitted source and interpretation as Artifact.Checker.batch_sound. Probe a second producer with equal bytes. Cache lifetime and worker isolation require runtime checks. | [test_reuse_index_within_worker](../../viper/tests/test_entity_resolution.py) | [test_reject_stale_index](../../viper/tests/test_entity_resolution.py) |
| <nobr><code>ER-VR-04</code></nobr> | <nobr><code>ER-04</code></nobr> | Construct weights (3, 4) on genes (B, A), mutate the source and verify the same gene order, shape (2,), dtype and exact float32 bits. Reject writes and attempts to restore write access. Accept an all-zero vector.<br>GeneProgram raises ValueError matching gene identifiers for a bare string such as ABC with three weights, an empty axis, duplicate or empty IDs, and non-string IDs including an integer and an unhashable list. Validate elements before hashing.<br>GeneProgram raises ValueError matching one float32 weight for the wrong rank, length or dtype and finite program for NaN or either infinity. | [test_preserve_center](../tests/programs/test_gene_program.py) | [test_reject_invalid_center](../tests/programs/test_gene_program.py) |
| <nobr><code>ER-VR-05</code></nobr> | <nobr><code>ER-05</code></nobr> | Freeze cosine_similarity with ordered, required GeneProgram roles left and right and a float result. Preserve the exact implementation and role types through a plan round trip.<br>Raise MetricError matching signature during authoring for missing roles, ambiguous annotations or conflicting metadata. Reject a corrupted frozen role declaration with VerificationError matching signature.<br>Realize Delivery.Call.Eligible and Delivery.Signature.correct from the actual ordered parameters and a frozen joint rule. Exercise equal-valued keys, permitted and forbidden aliases, and an invalid joint assignment that passes individual checks. Reject unsupported call conventions before entry. | [test_derive_ordered_roles](../../viper/tests/test_metric_signature.py) | [test_reject_incomplete_signature](../../viper/tests/test_metric_signature.py) |
| <nobr><code>ER-VR-06</code></nobr> | <nobr><code>ER-06</code></nobr> | Read two invocations with equal numerical values and different keys from one stage. Resolve each diagnostic component to its own occurrence, producer and binding after reload and verified reuse.<br>At receipt collection raise VerificationError matching invocation for duplicate occurrence IDs, missing binding evidence or links to another occurrence.<br>Exercise Delivery.Call.entry_iff, Delivery.Call.entry_sound and Delivery.Call.entry_iff_wire with Wire.verified and Probe.bound. Derive observations from the actual private arguments. Check the independent request and supplied witnesses using the pinned Lean executable, then invoke the pinned synchronous callable with the very same tuple. Instrument reference identity and order at entry with an asymmetric probe.<br>Require zero entries on an invalid witness, reversed roles, altered observation, invalid joint rule, stale reply, malformed frame or timeout. Demonstrate a deliberately reversed second projection fails the entry test even when the scalar agrees. Bind each successful reply to its fresh nonce and exact envelopes. | [test_roundtrip_bound_measurements](../../viper/tests/test_bound_measurement.py) | [test_reject_duplicate_invocation](../../viper/tests/test_bound_measurement.py) |
| <nobr><code>ER-VR-07</code></nobr> | <nobr><code>ER-07</code></nobr> | A zero vector on an aligned panel yields exactly the zero_norm reason with a verified binding and no numerical measurement. Nonzero aligned inputs yield a finite value.<br>VerificationError matching outcome rejects a fabricated reason, a reason alongside a scalar or an unexplained absence. A mismatched panel or missing key fails before the zero-norm decision.<br>Delivery.Call.rejected precludes modeled entry. Demonstrate zero actual entries on failed admission or delivery. Require a valid entry before the runtime zero_norm rule can apply. | [test_zero_norm_reason](../../viper/tests/test_bound_verification.py) | [test_reject_failure_as_undefined](../../viper/tests/test_bound_verification.py) |
| <nobr><code>ER-VR-08</code></nobr> | <nobr><code>ER-08</code></nobr> | Verify exact producer, output, interpretation, occurrence, ordered keys and outcome agreement. Invoke the comparator only for two eligible numerical outcomes.<br>VerificationError matching binding fires with zero comparator calls on a swapped role, wrong producer, altered decoder or changed key in either or both receipts, even at identical scores. A scalar outside tolerance then fails comparison.<br>Apply Artifact.Checker.agree only after both batches independently match one frozen request and source. At execution and reload check distinct authorized executions, original occurrence ownership, exact production payload and replay eligibility separately. Reject equal-valued role or occurrence substitutions with zero comparator calls. | [test_verify_expected_binding](../../viper/tests/test_bound_verification.py) | [test_reject_same_score_wrong_binding](../../viper/tests/test_bound_verification.py) |
| <nobr><code>ER-VR-AC-01</code></nobr> | <nobr><code>ER-AC-01</code></nobr> | Use the pinned 19 by 2000 fit. Check ID 13 at row 7 and ID 15 at row 8, compare with the float64 reference within 1e-12 absolute error and reload the exact measurement occurrence, producing artifact and keys.<br>At diagnostic reload, raise VerificationError matching diagnostic binding for a different occurrence or pair, including an equal-valued reversal. Confirm the existing restart consistency field remains distinct.<br>Exercise Bami.entry_exact_source and Profiles.ControlFit.batch_source for the two actual arguments. Independently compare every observed gene and word against the named source rows before entry. Reject a substituted row or reordered axis before comparison. Test a separate full-coverage claim for all 19 keys and reject the same claim with one key omitted. | [test_saved_center_cosine](../tests/programs/test_bound_cosine.py) | [test_reject_wrong_component](../tests/programs/test_bound_cosine.py) |
<!-- contract-protocol:generated:end -->

</details>

## 12. ContractTarget

| Responsibility | Owner |
|---|---|
| Program representation | BAMI `src/bami/programs.py` · `GeneProgram` · <nobr><code>ER-04</code></nobr> |
| Source columns and field declaration | BAMI `src/bami/programs.py` · `GeneProgramBank`, `src/bami/pipeline.py` · <nobr><code>ER-02</code></nobr> |
| Pinning and validated selection | VIPER `outputs.py`, `authoring.py`, `artifact_loaders.py`, `_workers/metrics.py` · <nobr><code>ER-01</code></nobr>, <nobr><code>ER-03</code></nobr> |
| Signature and agent-facing documentation | VIPER `metrics.py`, `authoring.py`, `_verification/plan.py` · <nobr><code>ER-05</code></nobr> |
| Invocation identity, storage, evidence and reuse | VIPER `metrics.py`, `execution/_metric.py`, `knowledge.py`, `reuse.py` · <nobr><code>ER-06</code></nobr> |
| Eligibility and comparison | VIPER `_verification/metrics.py`, `metrics.py` · <nobr><code>ER-07</code></nobr>, <nobr><code>ER-08</code></nobr> |
| Saved-run comparison and field | BAMI `src/bami/diagnostics/control_programs.py`, `scripts/inspect_control_programs.py` · <nobr><code>ER-AC-01</code></nobr> |

VIPER source paths are relative to `src/viper/`. Use the corresponding named tests above for closure. A verified binding identifies the expected arguments. Establishing delivery also requires evidence that the worker passed the checked objects in order. Scientific review owns the choice and interpretation of the metric.
