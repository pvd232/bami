import Bami.Certification.Reference
import Bami.Certification.Selection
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
  unless (files.map (·.fileName)).qsort (· < ·) == #["Reference.lean", "Selection.lean"] do
    throwError "update the certification module inventory"
  if env.contains `Bami.Certification.Selection.panel_counts then
    throwError "register and type-check panel_counts before extending this audit"
  let claims := #[target, ``ordered, ``present, ``select_spec, ``enumerate_spec,
    ``key_domain, ``unique_domain, ``unique_keys, ``rejected, ``boundaries, ``withoutRestart_iff, ``withoutRestart_order, ``panel_iff, ``eligible_iff, ``preserves_mean, ``reversal_iff, ``factor_gap, ``units_boundary]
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
    ``row_iff, ``scan_iff, ``rejected, ``boundaries]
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
