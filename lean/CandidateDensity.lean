import Bami.Metrics.CandidateDensityScreen
import Lean.Data.Json

open Lean Bami.Metrics.CandidateDensity

/-- Preserve each selected occurrence and exact squared distance. -/
private def encodeNeighbor (n : Neighbor) : Json :=
  Json.mkObj [
    ("index", toJson n.index),
    ("squared_units", toJson (toString n.squaredUnits))]

/-- The rational endpoints can be compared without floating-point conversion. -/
private def encodeRow (row : DensityRow) : Json :=
  Json.mkObj [
    ("candidate", toJson row.candidate),
    ("neighbors", toJson (row.neighbors.map encodeNeighbor)),
    ("lower", toJson (toString row.density.lower)),
    ("upper", toJson (toString row.density.upper))]

/-- Read [binary32 rows, neighborhood size] from standard input.
    The caller authenticates the fit artifact and the ordered gene axis. -/
def main : IO UInt32 := do
  let .ok input := Json.parse (← (← IO.getStdin).readToEnd) | return 2
  let .ok fields := input.getArr? | return 2
  let some rowJson := fields[0]? | return 2
  let some countJson := fields[1]? | return 2
  let .ok rows := (fromJson? rowJson : Except String (Array (Array Nat))) | return 2
  let .ok count := (fromJson? countJson : Except String Nat) | return 2
  let scores := if fields.size == 2 then analyze rows count (2 ^ 128)
    else if fields.size == 3 then do
      let js ← fields[2]?
      let hints ← (fromJson? js : Except String (Array (List Nat))).toOption
      analyzeScreened rows count (2 ^ 128) hints
    else none
  let some scores := scores
    | do
      IO.eprintln "Invalid candidate bank or neighborhood"
      return 1
  IO.println (toJson (scores.map encodeRow)).compress
  return 0
