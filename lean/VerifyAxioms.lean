import Bami.Certification.Selection
import Lean

open Lean Elab Command Bami.Certification.Selection

-- The independent type annotation is intentionally repeated at the audit boundary.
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
    unless !ty.hasMVar && actual.type == ty do throwError "selection type changed: {actual.type}"
  let env ← getEnv
  -- Require explicit registration as later PairBlocks add modules or targets.
  let modules ← System.FilePath.readDir "Bami/Certification"
  let files := modules.filter fun entry => entry.fileName.endsWith ".lean"
  unless files.map (·.fileName) == #["Selection.lean"] do
    throwError "update the certification module inventory"
  if env.contains `Bami.Certification.Selection.panel_counts then
    throwError "register and type-check panel_counts before extending this audit"
  let claims := #[target, ``ordered, ``present, ``select_spec, ``enumerate_spec,
    ``key_domain, ``unique_domain, ``unique_keys, ``rejected, ``boundaries, ``panel_iff, ``eligible_iff, ``preserves_mean]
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
