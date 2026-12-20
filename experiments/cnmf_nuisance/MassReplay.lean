import Bami.Metrics.Recovery
import Lean.Data.Json

open Lean

/-- Sum nonnegative binary32 mantissas grouped by exponent in units of 2^-149. -/
def units (bins : Array Nat) : Nat := Id.run do
  let mut total := 0
  for i in [:bins.size] do
    total := total + bins[i]! * 2 ^ (i - 1)
  return total

def main : IO UInt32 := do
  let .ok json := Json.parse (← (← IO.getStdin).readToEnd) | return 2
  let .ok rows := (fromJson? json : Except String (Array (Array Nat))) | return 2
  if rows.isEmpty || rows.any (fun r => r.size != 256 || r[255]! != 0) then return 2
  let base := units rows[0]!
  if base == 0 then return 2
  let some results := (rows.extract 1 rows.size).mapM (fun r =>
    Bami.Metrics.Recovery.average (units r : Rat) (base : Rat)) | return 1
  IO.println (toJson (results.map toString)).compress
  return 0
