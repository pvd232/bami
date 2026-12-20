import Bami.GeneCatalog

namespace Bami.GenePartitions

/-- Ordered gene assignments. Each list is an axis of a separate model
    population; concatenation retains the declared split and row order. -/
structure Partitions (α : Type) where
  fit : List α
  tune : List α
  hold : List α

def Partitions.all (p : Partitions α) : List α :=
  p.fit ++ p.tune ++ p.hold

/-- Every intervention occurs exactly once across the three lists. -/
def Valid (p : Partitions α) (genes : List α) : Prop :=
  p.all.Nodup ∧ ∀ x, x ∈ p.all ↔ x ∈ genes

/-- Translate each identity while preserving all partition positions. -/
def Partitions.map (p : Partitions α) (f : α → β) : Partitions β :=
  ⟨p.fit.map f, p.tune.map f, p.hold.map f⟩

theorem map_all (p : Partitions α) (f : α → β) :
    (p.map f).all = p.all.map f := by
  simp [Partitions.all, Partitions.map, List.map_append]

/-- An injective identity resolver preserves membership in either direction. -/
theorem map_mem_iff (f : α → β) (injective : Function.Injective f)
    (xs : List α) (x : α) :
    f x ∈ xs.map f ↔ x ∈ xs := by
  constructor
  · intro h
    obtain ⟨y, hy, eq⟩ := List.mem_map.mp h
    have hxy := injective eq
    simpa [hxy] using hy
  · intro h
    exact List.mem_map.mpr ⟨x, h, rfl⟩

/-- Mapping unique perturbation symbols through an injective catalog
    preserves uniqueness in the canonical gene axis. -/
theorem map_nodup (f : α → β) (injective : Function.Injective f)
    (xs : List α) (h : xs.Nodup) : (xs.map f).Nodup := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    rw [List.nodup_cons] at h
    simp only [List.map_cons, List.nodup_cons]
    exact ⟨fun hm => h.1 ((map_mem_iff f injective xs x).mp hm), ih h.2⟩

/-- Translating an exhaustive, disjoint source partition preserves
    exhaustive coverage and disjointness over the translated genes. -/
theorem map_valid (p : Partitions α) (genes : List α)
    (f : α → β) (injective : Function.Injective f)
    (h : Valid p genes) : Valid (p.map f) (genes.map f) := by
  constructor
  · rw [map_all]
    exact map_nodup f injective p.all h.1
  · intro y
    rw [map_all]
    simp only [List.mem_map]
    constructor
    · rintro ⟨x, hx, eq⟩
      exact ⟨x, (h.2 x).mp hx, eq⟩
    · rintro ⟨x, hx, eq⟩
      exact ⟨x, (h.2 x).mpr hx, eq⟩

/-- A source symbol receives the same FIT assignment after translation. -/
theorem fit_membership (p : Partitions α) (f : α → β)
    (injective : Function.Injective f) (x : α) :
    f x ∈ (p.map f).fit ↔ x ∈ p.fit :=
  map_mem_iff f injective p.fit x

theorem tune_membership (p : Partitions α) (f : α → β)
    (injective : Function.Injective f) (x : α) :
    f x ∈ (p.map f).tune ↔ x ∈ p.tune :=
  map_mem_iff f injective p.tune x

theorem hold_membership (p : Partitions α) (f : α → β)
    (injective : Function.Injective f) (x : α) :
    f x ∈ (p.map f).hold ↔ x ∈ p.hold :=
  map_mem_iff f injective p.hold x

end Bami.GenePartitions
