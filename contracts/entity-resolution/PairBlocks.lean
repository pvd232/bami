import Bridge
import Probe

/-! The executable claims used by the seven entity-resolution blocks.
    These imports use the pinned D2 implementation. The final theorem
    specializes its delivery result to the original decoded control fit. -/

open Artifact Delivery Profiles.ControlFit

-- ER-PB-01 · ER-VR-04. Python must realize and faithfully observe G and B(w).
#check Profiles.ControlFit.finiteWord
#check Delivery.Call.preparable
example : finiteWord 0 ∧ finiteWord (2^31) := by
  unfold finiteWord
  decide

-- ER-PB-02 · ER-VR-02. Admit every decoded row before forming a lookup.
#check Profiles.ControlFit.validate_iff
#check Profiles.ControlFit.admit_iff
#check Artifact.Table.admit_iff
example : (admit ["B","A"] [(15,[0,1]), (13,[2,3])]).isSome = true := by decide
example : (admit ["B","A"] [(15,[0,1]), (15,[0,1])]).isSome = false := by decide
example : (admit ["B","A"] [(15,[0,1]), (13,[2])]).isSome = false := by decide

-- ER-PB-03 · ER-VR-01, ER-VR-03. The source relation is independent of view.
#check ViperResolution.contract_iff
#check ViperResolution.IndexOK
#check ViperResolution.rows_unique
#check ViperResolution.projection_correct
#check Artifact.Table.relates
#check Artifact.Table.verify_iff
#check Profiles.ControlFit.exact_source
#check Artifact.Checker.batch_sound
#check Artifact.Checker.covers_iff_contract

-- Preserve a true hit, reject a zero projection and a false absence.
private def fixture : Table Nat (List String) (List Nat) :=
  ⟨["B","A"], [(15,[0,1]), (13,[2,3])], by decide⟩
example : fixture.verify 13 (some (["B","A"],[2,3])) 1 = true := by decide
example : fixture.verify 13 (some (["B","A"],[0,0])) 1 = false := by decide
example : fixture.verify 13 (some (["B","A"],[2,3])) 0 = false := by decide
example : fixture.verify 13 none 0 = false := by decide
example : fixture.verify 42 none 0 = true := by decide

-- ER-PB-04 · ER-VR-05. The signature supplies ordered names and a joint rule.
#check Delivery.Signature.correct
#check Delivery.Call.Eligible
#check Delivery.Call.rejected

-- ER-PB-05 · ER-VR-06. Check the supplied witnesses and deliver the same tuple.
#check Artifact.Checker.batch_sound
#check Delivery.Call.entry_iff
#check Delivery.Call.entry_sound
#check Delivery.Call.entry_iff_wire
#check Wire.verified
#check Probe.bound

-- ER-PB-06 · ER-VR-07, ER-VR-08. Agreement concerns observations only.
#check Delivery.Call.rejected
#check Artifact.Checker.agree

-- ER-PB-07 · ER-VR-AC-01. Recover source words at modeled parameter entry.
#check Profiles.ControlFit.batch_source
#check Artifact.Checker.covers_iff_contract
namespace Bami

/-- With honest decoding and observation, entry preserves the complete ordered
    request and the original gene IDs and weight words for every supplied row.
    Execution history, object identity, and numerical outcomes need runtime tests. -/
theorem entry_exact_source {P X : Type} [DecidableEq P]
    (p : Call Bank Nat (List String × List Nat) Nat P X)
    (profile : p.checker = Profiles.ControlFit.checker)
    (ids : List String) (rows : List (Nat × List Nat))
    (admitted : admit ids rows = some p.source)
    (ss : List (Slot Nat Nat X)) (args : List X)
    (entered : p.entry ss = some args) :
    args = ss.map Slot.arg ∧
    p.Eligible ((p.atEntry ss args).map Prod.fst) ∧
    Checker.Bound p.actualScope p.plannedScope p.reportedScope p.request
      ((p.atEntry ss args).map Prod.fst) ∧
    ∀ x i, (x, i) ∈ p.atEntry ss args →
      x.value.1 = ids ∧ rows[i]? = some (x.key, x.value.2) := by
  obtain ⟨checked, eligible, rfl⟩ := (p.entry_iff ss args).mp entered
  unfold Call.checked at checked
  rw [profile] at checked
  rw [p.atEntry_projection]
  exact ⟨rfl, eligible, batch_source admitted checked⟩

end Bami
#print axioms Bami.entry_exact_source
