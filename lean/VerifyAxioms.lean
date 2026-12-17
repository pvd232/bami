import Bami.Certification.Reference
import Bami.Certification.Selection
import Bami.Certification.Report
import Lean

open Lean Elab Command

-- Ignore bound names, including syntax hygiene. Preserve every binder mode,
-- including quantifiers below applications, lambda terms and local definitions.
private def groupStatement : Lean.Expr → Lean.Expr
  | .forallE _ t b i => .forallE .anonymous (groupStatement t) (groupStatement b) i
  | .lam _ t b i => .lam .anonymous (groupStatement t) (groupStatement b) i
  | .letE _ t v b i =>
    .letE .anonymous (groupStatement t) (groupStatement v) (groupStatement b) i
  | .app f a => .app (groupStatement f) (groupStatement a)
  | .proj n i e => .proj n i (groupStatement e)
  | .mdata m e => .mdata m (groupStatement e)
  | e => e

-- The independent type annotation is intentionally repeated at the audit boundary.
open Bami.Certification.Selection in
run_cmd do
  unless Lean.versionString == "4.37.0" do throwError "wrong toolchain"
  let target := ``Bami.Certification.Selection.groups_complete
  let expected ← `(∀ (src : Source) (keys : List Key) (proposal : Option (Source × List Entry)),
    check src keys proposal = true ↔ proposal = some (src, required src.rows keys))
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"
  let env ← getEnv
  -- Require explicit registration as later PairBlocks add modules or targets.
  let modules ← System.FilePath.readDir "Bami/Certification"
  let files := modules.filter fun entry => entry.fileName.endsWith ".lean"
  unless (files.map (·.fileName)).qsort (· < ·) == #["Reference.lean", "Report.lean", "Selection.lean"] do
    throwError "update the certification module inventory"
  let claims := #[target, ``ordered, ``present, ``select_spec, ``enumerate_spec,
    ``key_domain, ``unique_domain, ``unique_keys, ``rejected, ``boundaries, ``withoutRestart_iff, ``withoutRestart_order, ``panel_iff, ``eligible_iff, ``preserves_mean]
  unless (claims.filter (· == target)).size == 1 do
    throwError "expected exactly one axiom audit for {target}"
  for name in claims do
    let some idx := env.getModuleIdxFor? name | throwError "missing origin {name}"
    unless env.header.moduleNames[idx.toNat]! == `Bami.Certification.Selection do
      throwError "wrong module {name}"
    let .thmInfo info ← getConstInfo name | throwError "expected theorem {name}"
    let axs ← collectAxioms name
    for ax in axs do
      unless #[``propext, ``Classical.choice, ``Quot.sound].contains ax do
        throwError "forbidden axiom {ax} in {name}"
    logInfo m!"{name} : {info.type}\naxioms {axs}"

open Bami.Certification.Reference in
run_cmd do
  unless Lean.versionString == "4.37.0" do throwError "wrong toolchain"
  let target := ``Bami.Certification.Reference.independent_reference
  let expected ← `(∀ (is : List Input) (proposal : Option (List Result)),
    verify is proposal = true ↔
      ∃ rs, proposal = some rs ∧ inventory rs ∧ Aligned conforms is rs)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "reference type changed: {actual.type}"
  let env ← getEnv
  let claims := #[target, ``validGroup_iff, ``wellFormed_iff, ``products_spec, ``fields_spec, ``rounding_iff,
    ``row_iff, ``scan_iff, ``panel_reconstructed, ``rejected, ``boundaries]
  unless (claims.filter (· == target)).size == 1 do
    throwError "expected exactly one axiom audit for {target}"
  for name in claims do
    let some idx := env.getModuleIdxFor? name | throwError "missing origin {name}"
    unless env.header.moduleNames[idx.toNat]! == `Bami.Certification.Reference do
      throwError "wrong module {name}"
    let .thmInfo info ← getConstInfo name | throwError "expected theorem {name}"
    let axs ← collectAxioms name
    for ax in axs do
      unless #[``propext, ``Classical.choice, ``Quot.sound].contains ax do
        throwError "forbidden axiom {ax} in {name}"
    logInfo m!"{name} : {info.type}\naxioms {axs}"

open Bami.Certification.Selection

run_cmd do
  let target := ``Bami.Certification.Selection.multiplicity
  let expected ← `(∀ (cs : List Call),
    (cs.flatMap bindings).length = 4*cs.length ∧
    (cs.flatMap original).length = 12*cs.length ∧
    (uses (cs.flatMap original)).length = 24*cs.length)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.expansion
  let expected ← `(∀ (cs : List Call) (m : Mode),
    expand (graphOf cs m) = cs.flatMap original)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.graph_counts
  let expected ← `(∀ (cs : List Call) (proposal : Option Graphs),
    acceptGraphs cs proposal = true ↔
    workloadFacts cs ∧ proposal = some (modes.map (graphOf cs)) ∧
    (modes.map (graphOf cs)).map sizes = expectedSizes ∧
    (∀ m, expand (graphOf cs m) = cs.flatMap original) ∧
    (cs.flatMap bindings).length = 7912 ∧
    (uses (cs.flatMap original)).length = 47472 ∧
    (cs.flatMap original).length = 23736 ∧ cs.length * 7 = 13846)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.missing_graph
  let expected ← `(acceptGraphs [] none = false)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.events_iff
  let expected ← `(∀ (xs : List Action) (s : Bami.Certification.Selection.State),
    runEvents s xs = true ↔ legal s xs)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.one_resident
  let expected ← `(∀ (xs : List Action) (s : Bami.Certification.Selection.State) (h : legal s xs),
    xs.count .resident = if s = .unseen then 1 else 0)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.worker_iff
  let expected ← `(∀ (cs : List Call) (w : Worker),
    workerOK cs w = true ↔ validWorker cs w)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.observations_iff
  let expected ← `(∀ (cs : List Call) (p : Option (Worker × Worker)),
    both cs p = true ↔ ∃ a b, p = some (a,b) ∧ a.pid ≠ b.pid ∧ a.trace ≠ b.trace ∧
      validWorker cs a ∧ validWorker cs b)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.event_witness
  let expected ← `(runEvents .unseen [.resident,.retry,.spill,.restore] = true ∧
    runEvents .unseen [.resident,.resident] = false ∧
    runEvents .unseen [.restore] = false ∧ both [] none = false)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.recover_worker
  let expected ← `(∀ (cs : List Call) (w : Worker) (h : validWorker cs w),
    recovered cs w)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.panel_counts
  let expected ← `(∀ (rows : List Row) (pairs : List (Nat × Nat))
    (p : Option (Worker × Worker)),
    panelDecision rows pairs p = true ↔
    have cs := (required rows (domain pairs 12)).map toCall
    ∃ a b, p = some (a,b) ∧ a.pid ≠ b.pid ∧ a.trace ≠ b.trace ∧
      validWorker cs a ∧ validWorker cs b ∧ recovered cs a ∧ recovered cs b ∧
      (cs.flatMap bindings).length = 7912 ∧
      (uses (cs.flatMap original)).length = 47472 ∧
      (cs.flatMap original).length = 23736 ∧ cs.length * 7 = 13846)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.reject_worker
  let expected ← `(∀ (rows : List Row) (pairs : List (Nat × Nat)) (a b : Worker)
    (bad : workerOK ((required rows (domain pairs 12)).map toCall) a = false ∨
      workerOK ((required rows (domain pairs 12)).map toCall) b = false),
    panelDecision rows pairs (some (a,b)) = false)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.realizes_iff
  let expected ← `(∀ (g : IndexedGraph) (ids : List Nat) (es : List Shared),
    ids.map (follow g) = es.map (fun e => some e.2) ↔ realizes g ids es)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.paths_iff
  let expected ← `(∀ (cs : List Call) (gs : List IndexedGraph) (ms : List Mode),
    gs.map links = ms.map (fun m => (graphOf cs m).map (fun e => some e.2)) ↔
    allPaths cs gs ms)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.wired_iff
  let expected ← `(∀ (cs : List Call) (gs : List IndexedGraph),
    wired cs gs ↔ indexed cs gs)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.resolve_paths
  let expected ← `(∀ (cs : List Call) (g : IndexedGraph) (m : Mode)
    (h : links g = (graphOf cs m).map (fun e => some e.2)),
    resolved cs g = graphOf cs m)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.reject_counts
  let expected ← `(∀ (cs : List Call) (w : Worker)
    (bad : w.counts.map Prod.snd ≠ w.tables.map tableSizes),
    workerOK cs w = false)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let target := ``Bami.Certification.Selection.reject_split
  let expected ← `(∀ (cs : List Call) (w : Worker) (a b c g : IndexedGraph)
    (d : Nat × Nat) (size : g.dots.size = 4639)
    (tables : w.tables = [a,b,c,splitDot g d]), workerOK cs w = false)
  liftTermElabM do
    let ty ← Term.elabType expected
    Term.synthesizeSyntheticMVarsNoPostponing
    let ty ← instantiateMVars ty
    let actual ← getConstInfo target
    unless !ty.hasMVar && actual.levelParams.isEmpty &&
        (groupStatement actual.type).equal (groupStatement ty) do
      throwError "selection type changed: {actual.type}"

run_cmd do
  let env ← getEnv
  let claims := #[``multiplicity, ``expansion, ``graph_counts, ``missing_graph, ``events_iff, ``one_resident, ``worker_iff, ``observations_iff, ``event_witness, ``recover_worker, ``panel_counts, ``reject_worker, ``realizes_iff, ``paths_iff, ``wired_iff, ``resolve_paths, ``reject_counts, ``reject_split]
  unless (claims.filter (· == ``Bami.Certification.Selection.panel_counts)).size == 1 do
    throwError "expected exactly one panel_counts axiom audit"
  for name in claims do
    let some idx := env.getModuleIdxFor? name | throwError "missing origin {name}"
    unless env.header.moduleNames[idx.toNat]! == `Bami.Certification.Selection do
      throwError "wrong module {name}"
    let .thmInfo info ← getConstInfo name | throwError "expected theorem {name}"
    let axs ← collectAxioms name
    for ax in axs do
      unless #[``propext, ``Classical.choice, ``Quot.sound].contains ax do
        throwError "forbidden axiom {ax} in {name}"
    logInfo m!"{name} : {info.type}\naxioms {axs}"

run_cmd do
  for name in #[``Bami.Certification.Report.report_lineage,
      ``Bami.Certification.Report.bin_membership, ``Bami.Certification.Report.changed] do
    let env ← getEnv
    let some idx := env.getModuleIdxFor? name | throwError "missing origin {name}"
    unless env.header.moduleNames[idx.toNat]! == `Bami.Certification.Report do
      throwError "wrong module {name}"
    let .thmInfo info ← getConstInfo name | throwError "expected theorem {name}"
    let axs ← collectAxioms name
    for ax in axs do
      unless #[``propext, ``Classical.choice, ``Quot.sound].contains ax do
        throwError "forbidden axiom {ax} in {name}"
    logInfo m!"{name} : {info.type}\naxioms {axs}"
