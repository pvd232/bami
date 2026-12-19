import Bami.Metrics.Cosine
import Init.Data.List.Sort.Lemmas

/-!
Candidate density on the original binary32 gene coordinates. Every candidate
occurrence has an index in the flattened restart-by-component axis.
Distances, nearest-neighbor ordering and density decisions use exact arithmetic.
-/
namespace Bami.Metrics.CandidateDensity

open Bami.Metrics.Cosine
open Bami.Certification

set_option exponentiation.threshold 2048

/-- A different candidate occurrence and its exact squared distance in
    units of 2⁻²⁹⁸. The occurrence index resolves ties deterministically. -/
structure Neighbor where
  index : Nat
  squaredUnits : Nat
  deriving Repr, DecidableEq, Inhabited

/-- Lexicographic order: squared Euclidean distance, then occurrence index. -/
def before (a b : Neighbor) : Bool :=
  decide (a.squaredUnits < b.squaredUnits ∨
    (a.squaredUnits = b.squaredUnits ∧ a.index ≤ b.index))

theorem before_trans (a b c : Neighbor)
    (hab : before a b) (hbc : before b c) : before a c := by
  simp [before] at *
  omega

theorem before_total (a b : Neighbor) : before a b || before b a := by
  simp [before]
  omega

/-- Every other index in the original candidate axis. -/
def otherIndices (n i : Nat) : List Nat :=
  (List.range n).filter fun j => j != i

theorem otherIndices_complete (n i j : Nat) :
    j ∈ otherIndices n i ↔ j < n ∧ j ≠ i := by
  simp [otherIndices]

/-- A complete ordered permutation of the input followed by its prefix. -/
def nearest (neighbors : List Neighbor) (count : Nat) : List Neighbor :=
  (neighbors.mergeSort before).take count

theorem ordered_inventory (neighbors : List Neighbor) :
    (neighbors.mergeSort before).Perm neighbors ∧
    (neighbors.mergeSort before).Pairwise (fun a b => before a b = true) := by
  exact ⟨List.mergeSort_perm neighbors before,
    List.pairwise_mergeSort before_trans before_total neighbors⟩

theorem nearest_length (neighbors : List Neighbor) (count : Nat)
    (h : count ≤ neighbors.length) :
    (nearest neighbors count).length = count := by
  simp [nearest, Nat.min_eq_left h]

theorem nearest_mem {neighbors : List Neighbor} {count : Nat} {x : Neighbor}
    (h : x ∈ nearest neighbors count) : x ∈ neighbors := by
  exact List.mem_mergeSort.mp (List.mem_of_mem_take h)

/-- The common binary32 unit is 2⁻¹⁴⁹; its squared denominator is 2²⁹⁸. -/
def unitSquaredDenominator : Nat := 2 ^ 298

/-- If q is a squared distance in common integer units, the grid endpoints
    bound scale * sqrt(q / 2²⁹⁸). A perfect square uses a singleton. -/
def distanceGrid (q scale : Nat) : Nat × Nat :=
  let a := q * scale * scale
  let b := unitSquaredDenominator
  let k := Nat.sqrt (a / b)
  let last := if k * k * b == a then k else k + 1
  (k, last)

/-- Verify the two inclusive integer-square inequalities, without rounding. -/
theorem distance_grid_sound (q scale : Nat) :
    let p := distanceGrid q scale
    p.1 * p.1 * unitSquaredDenominator ≤ q * scale * scale ∧
    q * scale * scale ≤ p.2 * p.2 * unitSquaredDenominator := by
  exact square_certificate (q * scale * scale) unitSquaredDenominator (by decide)

/-- Rational bounds for the true distance. A zero distance is valid. -/
def distanceBounds (q scale : Nat) : Option Interval := do
  guard (scale > 0)
  let p := distanceGrid q scale
  return ⟨(p.1 : Rat) / scale, (p.2 : Rat) / scale⟩

/-- The density rule is strict: the exact distance must be less than tau.
    An enclosure crossing tau requires more precision. -/
def retain (density : Interval) (tau : Rat) : Option Bool :=
  if density.upper < tau then some true
  else if tau ≤ density.lower then some false
  else none

theorem retain_sound {density : Interval} {d tau : Rat} {keep : Bool}
    (hd : density.contains d) (hk : retain density tau = some keep) :
    keep = decide (d < tau) := by
  unfold Interval.contains at hd
  unfold retain at hk
  split at hk
  · rename_i h
    cases hk
    have hlt : d < tau := by grind
    simp [hlt]
  · split at hk
    · rename_i h
      cases hk
      have hn : ¬ d < tau := Rat.not_lt.mpr (Rat.le_trans h hd.1)
      simp [hn]
    · contradiction

/-- Sum squared coordinate differences on equal-length decoded rows. -/
def squaredDistance (x y : Array Int) : Nat := Id.run do
  let mut total := 0
  for a in x, b in y do
    let delta := (a - b).natAbs
    total := total + delta * delta
  return total

/-- Decode each original binary32 word and require aligned nonzero,
    nonnegative candidate vectors. -/
def prepare (rows : Array (Array Nat)) : Option (Array (Array Int)) := do
  guard (rows.size ≥ 2)
  let first ← rows[0]?
  guard (first.size > 0)
  let mut result := #[]
  for row in rows do
    guard (row.size = first.size)
    let coordinates ← row.mapM Selection.units
    guard (coordinates.all fun x => decide (0 ≤ x))
    guard (coordinates.any fun x => x != 0)
    result := result.push coordinates
  return result

/-- Compute each member of the full other-candidate inventory. -/
def distancesFrom (coords : Array (Array Int)) (i : Nat) : Option (List Neighbor) := do
  let x ← coords[i]?
  (otherIndices coords.size i).mapM fun j => do
    let y ← coords[j]?
    return ⟨j, squaredDistance x y⟩

/-- The density score retains its exact provenance and inclusive bounds. -/
structure DensityRow where
  candidate : Nat
  neighbors : List Neighbor
  density : Interval
  deriving Repr, DecidableEq, Inhabited

/-- Independently recover the nearest neighbors and mean true Euclidean
    distance directly from the candidate tensor's binary32 words. -/
def analyze (rows : Array (Array Nat)) (count scale : Nat) :
    Option (Array DensityRow) := do
  let coords ← prepare rows
  guard (count > 0 ∧ count < coords.size ∧ scale > 0)
  let mut result := #[]
  for i in [:coords.size] do
    let distances ← distancesFrom coords i
    let selected := nearest distances count
    let bounds ← selected.mapM fun n => distanceBounds n.squaredUnits scale
    let density ← mean bounds
    result := result.push ⟨i, selected, density⟩
  return result

#guard nearest [⟨3, 1⟩, ⟨1, 1⟩, ⟨0, 0⟩] 2 == [⟨0, 0⟩, ⟨1, 1⟩]
#guard distanceBounds unitSquaredDenominator 8 == some ⟨1, 1⟩
#guard distanceBounds (2 * unitSquaredDenominator) 8 == some ⟨11/8, 12/8⟩
#guard distanceBounds 0 8 == some ⟨0, 0⟩
#guard distanceBounds 0 0 == none
#guard retain ⟨1/2, 3/4⟩ (3/4) == none
#guard retain ⟨1, 1⟩ 1 == some false
#guard retain ⟨0, 0⟩ 1 == some true

-- The first and third occurrences have identical vectors; the middle
-- occurrence is equally distant from both and selects the earliest index.
#guard
  (analyze #[#[1065353216, 0], #[0, 1065353216], #[1065353216, 0]] 1 8).map
    (fun rows => rows.map fun row => row.neighbors.map Neighbor.index) ==
      some #[[2], [0], [0]]
#guard analyze #[#[0, 0], #[1065353216, 0]] 1 8 == none
#guard analyze #[#[1065353216, 0], #[0, 1065353216]] 2 8 == none

end Bami.Metrics.CandidateDensity
