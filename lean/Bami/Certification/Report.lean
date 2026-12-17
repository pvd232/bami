import Bami.Certification.Reference

namespace Bami.Certification.Report

open Bami.Certification.Reference

/-- Keep the original measurement identity even if two displayed values coincide. -/
structure Point where
  key : List Nat
  field : Nat
  value : Rat
  sign : Int
  deriving DecidableEq

def gap (r : Result) : Point :=
  ⟨r.key, 6, r.values[6]?.getD 0, r.sign⟩

def series (keep : Result → Bool) (rs : List Result) : List Point :=
  (rs.filter keep).map gap

def inBin (lo hi : Rat) (r : Result) : Bool :=
  decide (lo ≤ (gap r).value ∧ (gap r).value < hi)

def check (keep : Result → Bool) (rs : List Result) (proposed : List Point) : Bool :=
  decide (proposed = series keep rs)

/-- Selection preserves order, source keys, exact gaps and multiplicities. -/
theorem report_lineage (keep : Result → Bool) (rs : List Result) (proposed : List Point)
    (h : check keep rs proposed = true) :
    proposed.map Point.key = (rs.filter keep).map Result.key ∧
    proposed.map Point.value = (rs.filter keep).map (fun r => r.values[6]?.getD 0) ∧
    proposed.map Point.sign = (rs.filter keep).map Result.sign ∧
    proposed.length = (rs.filter keep).length ∧
    (∀ p ∈ proposed, p.field = 6) := by
  have hp : proposed = series keep rs := of_decide_eq_true h
  subst proposed
  simp [series, List.map_map, Function.comp_def, gap]
  rintro _ _ _ _ rfl
  rfl

theorem bin_membership (lo hi : Rat) (rs : List Result) (p : Point) :
    p ∈ series (inBin lo hi) rs ↔ p ∈ rs.map gap ∧ lo ≤ p.value ∧ p.value < hi := by
  constructor
  · intro h
    obtain ⟨r,hr,rfl⟩ := List.mem_map.mp h
    have both := List.mem_filter.mp hr
    exact ⟨List.mem_map.mpr ⟨r,both.1,rfl⟩, of_decide_eq_true both.2⟩
  · rintro ⟨h,hlo,hhi⟩
    obtain ⟨r,hr,rfl⟩ := List.mem_map.mp h
    exact List.mem_map.mpr ⟨r, List.mem_filter.mpr ⟨hr,decide_eq_true ⟨hlo,hhi⟩⟩, rfl⟩

theorem changed (keep : Result → Bool) (rs : List Result) (proposed : List Point) :
    check keep rs proposed = false ↔ proposed ≠ series keep rs := by
  simp [check]

end Bami.Certification.Report
