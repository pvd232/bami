import Bami.Metrics.CellRetention

namespace Bami.Metrics.CellQuality

/-- The three numbers used to decide whether one cell passes QC. -/
structure Scores where
  library : Rat
  detected : Rat
  concentration : Rat
deriving DecidableEq, Repr

def top20 (counts : List Nat) : Nat :=
  ((counts.mergeSort (· ≥ ·)).take 20).sum

private theorem sameSum {xs ys : List Nat} (h : xs.Perm ys) : xs.sum = ys.sum := by
  induction h with
  | nil => rfl
  | cons _ _ ih => simp [ih]
  | swap => simp [Nat.add_left_comm]
  | trans _ _ h₁ h₂ => exact h₁.trans h₂

/-- The largest twenty counts contribute at most the total library size. -/
theorem top20_le_total (counts : List Nat) : top20 counts ≤ counts.sum := by
  let sorted := counts.mergeSort (· ≥ ·)
  have same : sorted.sum = counts.sum := sameSum (List.mergeSort_perm counts _)
  have split : (sorted.take 20).sum + (sorted.drop 20).sum = counts.sum := by
    rw [← List.sum_append, List.take_append_drop, same]
  change (sorted.take 20).sum ≤ counts.sum
  omega

/-- A model of integer counts. Numerical log1p is an explicit parameter. -/
def measure (log1p : Nat → Rat) (row : List Nat) : Option Scores :=
  if row.sum = 0 then none else
    some ⟨log1p row.sum, log1p (row.filter (· != 0)).length,
      (top20 row : Rat) / row.sum * 100⟩

/-- Average the two middle entries. For odd lengths they coincide. -/
def median (values : List Rat) : Option Rat := do
  let sorted := values.mergeSort (· ≤ ·)
  let low ← sorted[(sorted.length - 1) / 2]?
  let high ← sorted[sorted.length / 2]?
  return (low + high) / 2

/-- Compute the median absolute deviation on the control population. -/
def bounds (k : Rat) (values : List Rat) : Option (Rat × Rat) := do
  let center ← median values
  let mad ← median (values.map fun x => max (x - center) (center - x))
  return (center - k * mad, center + k * mad)

def inside (interval : Rat × Rat) (x : Rat) : Bool :=
  decide (interval.1 ≤ x ∧ x ≤ interval.2)

/-- Fit all three intervals once across the full set of controls. -/
def decisions (k : Rat) (cells : List (Bool × Scores)) :
    Option (List CellRetention.Cell) := do
  guard (k > 0)
  let controls := (cells.filter Prod.fst).map Prod.snd
  let a ← bounds k (controls.map Scores.library)
  let b ← bounds k (controls.map Scores.detected)
  let c ← bounds k (controls.map Scores.concentration)
  return cells.map fun (control, x) =>
    ⟨control, inside a x.library && inside b x.detected && inside c x.concentration⟩

/-- Fail the entire calculation if a cell has no defined scores. -/
def qc (log1p : Nat → Rat) (k : Rat) (rows : List (Bool × List Nat)) :
    Option (List CellRetention.Cell) := do
  let cells ← rows.mapM fun (control, row) => do
    let scores ← measure log1p row
    pure (control, scores)
  decisions k cells

/-- The retention policy preserves every perturbed cell, including QC failures. -/
theorem selection (cell : CellRetention.Cell) :
    CellRetention.keep cell = true ↔ cell.isControl = false ∨ cell.passesQC = true := by
  cases cell with
  | mk c p => cases c <;> cases p <;> decide

#guard median [] = none
#guard median [9, 1, 5, 3] = some 4
#guard bounds 2 [1, 2, 3] = some (0, 4)
#guard inside (0, 4) 4
#guard (measure Nat.cast [0, 0]).isNone
#guard (measure Nat.cast (List.replicate 21 1)).map Scores.concentration = some (20 / 21 * 100)
#guard (qc Nat.cast 5 [(false, [10])]).isNone
#guard (qc Nat.cast 5 [(true, [10]), (true, [10]), (true, [500]), (false, [500])]).map
  (List.map CellRetention.keep) = some [true, true, false, true]

end Bami.Metrics.CellQuality
