import Std

namespace Bami.Metrics.Recovery

/-- Equal-weight average of supplied partition scores. Empty panels are undefined. -/
def average (score_sum partitions : Rat) : Option Rat :=
  if partitions = 0 then none else some (score_sum / partitions)

/-- A panel with the same score in every partition has that score as its mean. -/
theorem constant_panel (score partitions : Rat) (h : partitions ≠ 0) :
    average (score * partitions) partitions = some score := by
  simp [average, h, Rat.div_def, Rat.mul_assoc, Rat.mul_inv_cancel]

#guard average 0 0 == none
#guard average (3/2) 2 == some (3/4)

end Bami.Metrics.Recovery
