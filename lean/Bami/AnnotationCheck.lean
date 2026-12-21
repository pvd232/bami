import Bami.Annotations

namespace Bami.AnnotationCheck

open Bami.Annotations

/-- Membership ignores repeated protein-level witnesses. -/
def sameTerms (xs ys : List Term) : Bool :=
  xs.all (fun t => ys.contains t) && ys.all (fun t => xs.contains t)

theorem sameTerms_spec (xs ys : List Term) :
    sameTerms xs ys = true ↔ ∀ t, t ∈ xs ↔ t ∈ ys := by
  simp only [sameTerms, Bool.and_eq_true, List.all_eq_true, List.contains_iff_mem]
  constructor
  · intro ⟨h₁, h₂⟩ t
    exact ⟨h₁ t, h₂ t⟩
  · intro h
    exact ⟨fun t ht => (h t).mp ht, fun t ht => (h t).mpr ht⟩

/-- Recover the terms selected by a candidate row using bounded indices. -/
def positiveTerms (columns : Array Term) (row : Fin columns.size → Bool) : List Term :=
  (List.finRange columns.size).filterMap fun j =>
    if row j then some columns[j] else none

theorem positiveTerms_spec (columns : Array Term) (row : Fin columns.size → Bool)
    (t : Term) :
    t ∈ positiveTerms columns row ↔
      ∃ j : Fin columns.size, row j = true ∧ columns[j] = t := by
  simp only [positiveTerms, List.mem_filterMap, List.mem_finRange, true_and]
  constructor
  · rintro ⟨j, hj⟩
    split at hj
    · exact ⟨j, by assumption, Option.some.inj hj⟩
    · simp at hj
  · rintro ⟨j, hj, rfl⟩
    exact ⟨j, by simp [hj]⟩

/-- Compare the observed positive coordinates against the independently
    enumerated memberships in the pinned sources. -/
def checkRow (s : Sources) (g : GeneId) (columns : Array Term)
    (row : Fin columns.size → Bool) : Bool :=
  sameTerms (positiveTerms columns row) (geneTerms s g)

/-- Unique column identities and vocabulary coverage make set equality
    equivalent to Boolean equality at every coordinate. -/
theorem checkRow_spec (s : Sources) (g : GeneId) (columns : Array Term)
    (row : Fin columns.size → Bool)
    (unique : ∀ i j : Fin columns.size, columns[i] = columns[j] → i = j)
    (complete : ∀ t, Recorded s g t → ∃ j : Fin columns.size, columns[j] = t) :
    checkRow s g columns row = true ↔
      ∀ j : Fin columns.size, row j = true ↔ Recorded s g columns[j] := by
  rw [checkRow, sameTerms_spec]
  simp only [positiveTerms_spec, geneTerms_spec]
  constructor
  · intro h j
    constructor
    · intro hj
      exact (h columns[j]).mp ⟨j, hj, rfl⟩
    · intro hj
      obtain ⟨k, hk, eq⟩ := (h columns[j]).mpr hj
      have hkj := unique k j eq
      simpa [hkj] using hk
  · intro h t
    constructor
    · rintro ⟨j, hj, rfl⟩
      exact (h j).mp hj
    · intro ht
      obtain ⟨j, eq⟩ := complete t ht
      exact ⟨j, (h j).mpr (eq ▸ ht), eq⟩

/-- Check every row of a candidate with fixed, validated axes. -/
def checkRows (s : Sources) (genes : Array GeneId) (columns : Array Term)
    (matrix : Fin genes.size → Fin columns.size → Bool) : Bool :=
  (List.finRange genes.size).all fun i => checkRow s genes[i] columns (matrix i)

theorem checkRows_spec (s : Sources) (genes : Array GeneId) (columns : Array Term)
    (matrix : Fin genes.size → Fin columns.size → Bool)
    (unique : ∀ i j : Fin columns.size, columns[i] = columns[j] → i = j)
    (complete : ∀ i : Fin genes.size, ∀ t, Recorded s genes[i] t →
      ∃ j : Fin columns.size, columns[j] = t) :
    checkRows s genes columns matrix = true ↔
      ∀ (i : Fin genes.size) (j : Fin columns.size),
        matrix i j = true ↔ Recorded s genes[i] columns[j] := by
  simp only [checkRows, List.all_eq_true, List.mem_finRange, true_implies]
  exact ⟨fun h i => (checkRow_spec s genes[i] columns (matrix i) unique (complete i)).mp (h i),
    fun h i => (checkRow_spec s genes[i] columns (matrix i) unique (complete i)).mpr (h i)⟩

end Bami.AnnotationCheck
