import Bami.Metrics.Cosine
import Lean.Data.Json

/-!
Replay the frozen control fit. The caller authenticates the original files.
Lean reconstructs memberships from the labels and uses the original row order
for every dot product. Restart numbers in the report start at one.
-/
namespace Bami.Metrics.RestartSimilarity

open Bami.Metrics.Cosine
open Bami.Certification
open Lean (Json toJson)

/-- Binary32 coordinates share the factor 2⁻¹⁴⁹. It cancels in each cosine. -/
structure Candidate where
  coordinates : Array Int
  squaredNorm : Nat

private def dot (x y : Array Int) : Int := Id.run do
  let mut total := 0
  for a in x, b in y do
    total := total + a * b
  return total

abbrev Group := List Candidate
abbrev Bank := Std.HashMap (Nat × Nat) Group

/-- Each candidate belongs to exactly one (program, restart) group. -/
private def prepare (labels : Array Nat) (rows : Array (Array Nat)) : Option Bank := do
  guard (labels.size = 360 ∧ rows.size = 360)
  let mut bank : Bank := {}
  for i in [:360] do
    let row ← rows[i]?
    let label ← labels[i]?
    guard (row.size = 2000 ∧ label < 30)
    let x ← row.mapM Selection.units
    let norm := (dot x x).natAbs
    guard (norm > 0)
    let key := (label, i / 30 + 1)
    bank := bank.insert key (⟨x, norm⟩ :: bank.getD key [])
  return bank.map fun _ group => group.reverse

/-- Normalize each pair before averaging. Group sizes can differ. -/
def similarity (scale : Nat) (left right : Group) : Option Interval := do
  let mut pairs := []
  for x in left do
    for y in right do
      let d := dot x.coordinates y.coordinates
      let b := x.squaredNorm * y.squaredNorm
      pairs := (← enclose scale d b) :: pairs
  mean pairs

/-- Preserve the seven original field positions. The last field uses both
    unrounded intervals, even when the displayed components round differently. -/
def fields (ac bd ad bc : Interval) : List Interval :=
  let same := divide (add ac bd) 2
  let swapped := divide (add ad bc) 2
  [ac, bd, ad, bc, same, swapped, subtract same swapped]

theorem gap_contains {ac bd ad bc : Interval} {x y z w : Rat}
    (h₁ : ac.contains x) (h₂ : bd.contains y)
    (h₃ : ad.contains z) (h₄ : bc.contains w) :
    (subtract (divide (add ac bd) 2) (divide (add ad bc) 2)).contains ((x + y)/2 - (z + w)/2) := by
  exact subtract_contains
    (divide_contains (add_contains h₁ h₂) (n := 2) (by decide))
    (divide_contains (add_contains h₃ h₄) (n := 2) (by decide))

/-- The rational endpoints accompany every accepted binary64 word. -/
private def encode (x : Interval) : Option Json := do
  let bits ← rounded x
  return Json.mkObj [("lower", toJson (toString x.lower)),
    ("upper", toJson (toString x.upper)), ("bits", toJson bits)]

private def restarts (bank : Bank) (p : Nat) : List Nat :=
  (List.range' 1 12).filter fun r => bank.contains (p, r)

/-- Cache each within-program group comparison for the separation panel. -/
private def evaluate (bank : Bank) (pairs : List (Nat × Nat)) (scale : Nat) :
    Option Json := do
  let retained := (List.range 30).filter fun p => (restarts bank p).length ≥ 9
  guard (retained.length = 19)
  let mut within : Std.HashMap (Nat × Nat × Nat) Interval := {}
  let mut programs : Array Json := #[]
  let mut scores := []
  for p in retained do
    let mut values := []
    let rs := restarts bank p
    for r in rs do
      for s in rs do
        if r < s then
          let v ← similarity scale (← bank[(p,r)]?) (← bank[(p,s)]?)
          within := within.insert (p,r,s) v
          values := v :: values
    let score ← mean values
    scores := score :: scores
    programs := programs.push (Json.mkObj [
      ("program", toJson p), ("restart_pairs", toJson values.length),
      ("consistency", ← encode score)])

  -- Both programs must occur in both restarts for a swap to be meaningful.
  let mut comparisons : Array Json := #[]
  let mut gaps := []
  let mut positive := 0
  let mut negative := 0
  for (a,b) in pairs do
    guard (a < b ∧ a ∈ retained ∧ b ∈ retained)
    for r in [1:13] do
      let some ar := bank[(a,r)]? | continue
      let some br := bank[(b,r)]? | continue
      for s in [r+1:13] do
        let some as' := bank[(a,s)]? | continue
        let some bs := bank[(b,s)]? | continue
        let ac ← within[(a,r,s)]?
        let bd ← within[(b,r,s)]?
        let ad ← similarity scale ar bs
        let bc ← similarity scale br as'
        let values := fields ac bd ad bc
        let gap ← values[6]?
        let direction ← sign gap
        if direction > 0 then positive := positive + 1
        if direction < 0 then negative := negative + 1
        gaps := gap :: gaps
        comparisons := comparisons.push (Json.mkObj [
          ("key", toJson [a,b,r,s]), ("sign", toJson direction),
          ("fields", toJson (← values.mapM encode))])

  guard (comparisons.size = 1978)
  return Json.mkObj [
    ("programs", toJson programs), ("comparisons", toJson comparisons),
    ("mean_consistency", ← encode (← mean scores)),
    ("mean_separation", ← encode (← mean gaps)),
    ("original_favored", toJson positive), ("swap_favored", toJson negative),
    ("ties", toJson (comparisons.size - positive - negative))]

/-- Refine a numerical ambiguity. Reject malformed or unresolved panels. -/
def analyze (labels : Array Nat) (rows : Array (Array Nat))
    (pairs : List (Nat × Nat)) : Option Json := do
  guard (pairs.length = 51 ∧ pairs.eraseDups.length = 51)
  let bank ← prepare labels rows
  [128, 256, 512].findSome? fun precision => evaluate bank pairs (2 ^ (precision : Nat))

#guard similarity 128 [] [] == none
#guard similarity 128 [⟨#[1, 0], 1⟩, ⟨#[0, 2], 4⟩] [⟨#[3, 0], 9⟩] ==
  some ⟨1/2, 1/2⟩
#guard (fields ⟨1,1⟩ ⟨1,1⟩ ⟨0,0⟩ ⟨0,0⟩)[6]? == some ⟨1,1⟩
#guard (fields ⟨0,0⟩ ⟨0,0⟩ ⟨1,1⟩ ⟨1,1⟩)[6]? == some ⟨-1,-1⟩

end Bami.Metrics.RestartSimilarity

