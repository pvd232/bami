import Bami.Metrics.Recovery
import Bami.Metrics.PopulationRate
import Lean.Data.Json

open Lean

/-- Each row is denominator, observed numerator, and null numerators.
    The common denominator represents the stored binary64 scores exactly. -/
def replay (row : Array Int) : Option Json := do
  guard (row.size > 2)
  let denominator : Int ← row[0]?
  guard (denominator > 0)
  let observed : Int ← row[1]?
  let scores := row.extract 2 row.size
  let total : Int := scores.foldl (· + ·) 0
  let exceeding : Nat := scores.toList.countP (fun x => observed ≤ x)
  let mean ← Bami.Metrics.Recovery.average
    ((total : Rat) / (denominator : Rat)) (scores.size : Rat)
  let tail ← Bami.Metrics.PopulationRate.rate
    ((exceeding + 1 : Nat) : Rat) ((scores.size + 1 : Nat) : Rat)
  let excess := (observed : Rat) / (denominator : Rat) - mean
  return toJson [toString mean, toString excess, toString tail, toString exceeding]

def main : IO UInt32 := do
  let .ok json := Json.parse (← (← IO.getStdin).readToEnd) | return 2
  let .ok rows := (fromJson? json : Except String (Array (Array Int))) | return 2
  let some results := rows.mapM replay | return 1
  IO.println (toJson results).compress
  return 0
