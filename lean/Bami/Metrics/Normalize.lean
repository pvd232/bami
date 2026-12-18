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

end Bami.Metrics.Normalize
