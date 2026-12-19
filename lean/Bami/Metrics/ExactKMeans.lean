import Bami.Metrics.CandidateDensityScreen

/-! Exact nonnegative binary32 centroid reduction, rounding cells,
and independent final Lloyd-assignment verification. -/
namespace Bami.Metrics.ExactKMeans
open Bami.Certification
open Bami.Metrics.CandidateDensity

/-- Recombine the two limbs of a shifted significand without rounding. -/
theorem split_limb (v : Nat) :
    v % (2 ^ 32) + (2 ^ 32) * (v / (2 ^ 32)) = v :=
  Nat.mod_add_div v (2 ^ 32)

/-- A bounded number of limb contributions cannot overflow signed int64. -/
theorem limb_bound (n : Nat) (hn : n < 2 ^ 31) :
    n * (2 ^ 32 - 1) < 2 ^ 63 := by omega

/-- Each long-division step stays within signed int64. -/
theorem division_bound (r digit count : Nat)
    (hc : count < 2 ^ 31) (hr : r < count) (hd : digit < 2 ^ 32) :
    r * 2 ^ 32 + digit < 2 ^ 63 := by omega

/-- Midpoint tests for nearest-even on ordered adjacent binary32 values.
A boundary tie belongs to the even significand. Values are common units. -/
def midpointCell (total count prev center next word : Nat) : Prop :=
    (count * (prev + center) < 2 * total ∨
      (count * (prev + center) = 2 * total ∧ word % 2 = 0)) ∧
    (2 * total < count * (center + next) ∨
      (2 * total = count * (center + next) ∧ word % 2 = 0))

instance (s n l c u w : Nat) : Decidable (midpointCell s n l c u w) := by
  unfold midpointCell
  infer_instance

/-- Both adjacent values are at least as far away after scaling by count. -/
theorem midpoint_sound (s n l c u w : Nat)
    (hl : l ≤ c) (hu : c ≤ u)
    (h : midpointCell s n l c u w) :
    gap s (n*c) ≤ gap s (n*l) ∧ gap s (n*c) ≤ gap s (n*u) := by
  have h1 := Nat.mul_le_mul_left n hl
  have h2 := Nat.mul_le_mul_left n hu
  unfold midpointCell at h
  simp only [Nat.mul_add] at h
  unfold gap
  omega

def nonnegativeUnits (w : Nat) : Option Nat := do
  let z ← Selection.units w
  guard (0 ≤ z)
  return z.toNat

/-- Check exact neighbors of each finite positive binary32 encoding.
Zero and the largest finite encoding have one-sided cells. -/
def roundedCentroid (total count word : Nat) : Bool := Id.run do
  if count == 0 || word > 0x7F7FFFFF then return false
  let some c := nonnegativeUnits word | return false
  if word == 0 then return 2 * total ≤ count
  let some lo := nonnegativeUnits (word - 1) | return false
  if word == 0x7F7FFFFF then
    return decide ((count * (lo+c) < 2*total ∨
      (count * (lo+c) = 2*total ∧ word % 2 = 0)) ∧ total ≤ count*c)
  let some hi := nonnegativeUnits (word + 1) | return false
  return decide (midpointCell total count lo c hi word)

/-- Normal finite encodings accepted by the checker satisfy the exact cell. -/
theorem rounded_centroid_cell (s n w l c u : Nat)
    (hn : n > 0) (hw : 0 < w ∧ w < 0x7F7FFFFF)
    (hl : nonnegativeUnits (w-1) = some l)
    (hc : nonnegativeUnits w = some c)
    (hu : nonnegativeUnits (w+1) = some u)
    (h : roundedCentroid s n w = true) : midpointCell s n l c u w := by
  simp [roundedCentroid, Nat.ne_of_gt hn, Nat.ne_of_gt hw.1,
    Nat.not_lt_of_ge (Nat.le_of_lt hw.2), Nat.ne_of_lt hw.2, hl, hc, hu] at h
  exact h

-- A K-means center may be zero, and k=1 is valid.
def decodeMatrix (rows : Array (Array Nat)) : Option (Array (Array Nat)) := do
  let first ← rows[0]?
  guard (first.size > 0)
  rows.mapM fun row => do
    guard (row.size = first.size)
    row.mapM nonnegativeUnits

theorem carry_bound (n carry : Nat) (hn : n < 2 ^ 31) (hc : carry ≤ n) :
    n * (2 ^ 32 - 1) + carry < 2 ^ 63 := by omega

/-- Recompute each cluster's exact coordinate totals from original words.
Rows with missing/invalid labels or empty clusters fail. -/
def verifyCentroids (rows : Array (Array Nat)) (labels : Array Nat)
    (centers : Array (Array Nat)) : Option (Array (Array Nat) × Array (Array Nat)) := do
  let x ← decodeMatrix rows
  let c ← decodeMatrix centers
  let n := x.size
  let k := c.size
  let first ← x[0]?
  let p := first.size
  guard (labels.size = n ∧ k ≤ n)
  guard (c.all fun row => row.size == p)
  let mut counts := Array.replicate k (0 : Nat)
  let mut totals := Array.replicate k (Array.replicate p (0 : Nat))
  for i in [:n] do
    let a ← labels[i]?
    let row ← x[i]?
    let old ← totals[a]?
    let count ← counts[a]?
    totals := totals.set! a (old.zipWith (· + ·) row)
    counts := counts.set! a (count + 1)
  for a in [:k] do
    let total ← totals[a]?
    let count ← counts[a]?
    let words ← centers[a]?
    guard (count > 0)
    for b in [:p] do
      let s ← total[b]?
      let w ← words[b]?
      guard (roundedCentroid s count w)
  return (x,c)

/-- Verify every final assignment against exact distances to the rounded
centers, with an exact lower bound to avoid unnecessary big-integer work. -/
def checkedInertia (rows : Array (Array Nat)) (labels : Array Nat)
    (centers : Array (Array Nat)) : Option Nat := do
  let (x,c) ← verifyCentroids rows labels centers
  let x := x.map fun row => row.toList
  let c := c.map fun row => row.toList
  let grid := 2 ^ 125
  let gx := x.map (List.map (· / grid))
  let gc := c.map (List.map (· / grid))
  let mut inertia := 0
  for i in [:x.size] do
    let a ← labels[i]?
    let r ← x[i]?
    let best := exactSum r c[a]!
    inertia := inertia + best
    for j in [:c.size] do
      if j != a then
        let lower := coarseSumFast gx[i]! gc[j]! * (grid * grid)
        if lower ≤ best then
          let actual := exactSum r c[j]!
          guard (best < actual ∨ (best = actual ∧ a < j))
  return inertia

def verifyLloyd (rows : Array (Array Nat)) (labels : Array Nat)
    (centers : Array (Array Nat)) : Bool :=
  (checkedInertia rows labels centers).isSome

#guard roundedCentroid 1 2 0
#guard !(roundedCentroid 1 2 1)
#guard roundedCentroid 3 2 2
#guard roundedCentroid 0 1 0
#guard verifyLloyd #[#[1065353216, 0], #[1065353216, 0], #[0, 1065353216]]
  #[0,0,1] #[#[1065353216,0],#[0,1065353216]]
#guard !(verifyLloyd #[#[1065353216, 0], #[1065353216, 0], #[0, 1065353216]]
  #[0,0,1] #[#[1065353215,0],#[0,1065353216]])

end Bami.Metrics.ExactKMeans
