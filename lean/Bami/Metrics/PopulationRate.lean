import Bami.Metrics.CellRetention

namespace Bami.Metrics.PopulationRate

/-- A ratio of exact counts. An empty population has no defined rate. -/
def rate (kept total : Rat) : Option Rat :=
  if total = 0 then none else some (kept / total)

/-- On positive counts this is exactly the fraction used by cell retention. -/
theorem agrees (kept total : Nat) (h : total ≠ 0) :
    rate kept total = some (CellRetention.fraction kept total) := by
  simp [rate, CellRetention.fraction, h]

end Bami.Metrics.PopulationRate
