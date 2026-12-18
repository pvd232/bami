import Std

namespace Bami.Metrics.Normalize

/-- Exact scaling before rounding and log1p. -/
def scale (target : Rat) (row : List Rat) : List Rat :=
  row.map fun count => (target / row.sum) * count

private theorem sum_scaled (factor : Rat) (row : List Rat) :
    (row.map fun count => factor * count).sum = factor * row.sum := by
  induction row with
  | nil => simp
  | cons x xs ih => simp [ih, Rat.mul_add]

/-- The exact target defines the reference for the measured floating-point error. -/
theorem hits_target (target : Rat) (row : List Rat) (h : row.sum ≠ 0) :
    (scale target row).sum = target := by
  unfold scale
  rw [sum_scaled, Rat.div_mul_cancel h]

#guard scale 100 [1, 3, 0] = [25, 75, 0]
#guard (scale 100 [1, 2]).sum = 100

/-- Separation of the ordered endpoints of a pre-log deviation. -/
def scalingError (upper lower : Rat) : Option Rat := some (upper - lower)

private def larger (a b : Rat) : Rat := if a ≥ b then a else b

/-- Choose the extreme farther from the target. This also covers a target
outside the observed interval and the case of equal distances. -/
theorem extreme_error (lo hi target : Rat) :
    (if target - lo ≥ hi - target then scalingError target lo
     else scalingError hi target) = some (larger (target - lo) (hi - target)) := by
  unfold scalingError larger
  split <;> rfl

/-- The selected error bounds both signed deviations of every measured row. -/
theorem bounds_row (lo hi target x : Rat) (hl : lo ≤ x) (hh : x ≤ hi) :
    larger (target - x) (x - target) ≤ larger (target - lo) (hi - target) := by
  unfold larger
  split <;> split <;> grind

#guard scalingError (100 + 1 / 262144) 100 = some (1 / 262144)

end Bami.Metrics.Normalize
