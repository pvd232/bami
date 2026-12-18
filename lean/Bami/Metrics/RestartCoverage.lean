import Std

namespace Bami.Metrics.RestartCoverage

/-- Count members left after removing a subset. -/
def remaining (total excluded : Rat) : Option Rat := some (total - excluded)

theorem partition (included excluded : Nat) :
    remaining ((included : Rat) + excluded) excluded = some included := by
  simp [remaining, Rat.add_sub_cancel]

/-- Average of program coverage fractions, each with the same restart count. -/
def meanCoverage (observed programs restarts : Rat) : Option Rat :=
  if programs * restarts = 0 then none else some (observed / (programs * restarts))

theorem equal_weight (observed programs restarts : Rat) (hp : programs ≠ 0)
    (hr : restarts ≠ 0) :
    meanCoverage observed programs restarts = some ((observed / restarts) / programs) := by
  simp [meanCoverage, Rat.mul_eq_zero, hp, hr, Rat.div_def, Rat.inv_mul_rev, Rat.mul_assoc]

#guard remaining 5 2 = some 3
#guard meanCoverage 5 2 3 = some (5 / 6)
#guard meanCoverage 0 0 3 = none

end Bami.Metrics.RestartCoverage
