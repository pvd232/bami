import Bami.Metrics.RestartSimilarity

open Lean

/-- Accept [labels, binary32 rows, program pairs] on stdin. The caller pins
    the source files. This standalone replay issues no VIPER publication. -/
def main : IO UInt32 := do
  let .ok input := Json.parse (← (← IO.getStdin).readToEnd) | return 2
  let .ok (labels, rows, pairs) := (fromJson? input :
      Except String (Array Nat × Array (Array Nat) × List (Nat × Nat))) | return 2
  let some report := Bami.Metrics.RestartSimilarity.analyze labels rows pairs
    | do
      IO.eprintln "Invalid restart inventory, undefined cosine or ambiguous result"
      return 1
  IO.println report.compress
  return 0
