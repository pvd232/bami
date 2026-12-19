import Bami.Metrics.Recovery
import Lean.Data.Json

/-! Batch replay of exact recovery means, using the same rational specification
as VIPER's certified aggregate metric. Each row supplies two rational endpoint
sums and their population denominator. -/

open Lean Bami.Metrics.Recovery

def replayMean (row : Array Int) : Option (List String) := do
  guard (row.size = 5 ∧ row[1]! > 0 ∧ row[3]! > 0 ∧ row[4]! > 0)
  let lo ← average ((row[0]! : Rat) / (row[1]! : Rat)) (row[4]! : Rat)
  let hi ← average ((row[2]! : Rat) / (row[3]! : Rat)) (row[4]! : Rat)
  guard (lo ≤ hi)
  return [toString lo, toString hi]

#guard replayMean #[1,2,3,4,2] == some ["1/4", "3/8"]
#guard replayMean #[0,1,0,1,0] == none

def main : IO UInt32 := do
  let raw ← (← IO.getStdin).readToEnd
  let .ok doc := Json.parse raw | return 1
  let .ok rows := fromJson? (α := Array (Array Int)) doc | return 1
  let some result := rows.mapM replayMean | return 1
  IO.println (toJson result).compress
  return 0
