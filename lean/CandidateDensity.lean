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

/-- A little-endian unsigned binary32 word from a shape-checked packet. -/
def readWord (data : ByteArray) (i : Nat) : Nat :=
  data[i]!.toNat + 256 * data[i+1]!.toNat +
    65536 * data[i+2]!.toNat + 16777216 * data[i+3]!.toNat

/-- [n, p, L] as little-endian u32 followed by n*p binary32 words
and n*L witness indices. Reject truncated and trailing data. -/
def decodeBinary (data : ByteArray) :
    Option (Array (Array Nat) × Nat × Array (List Nat)) := do
  guard (data.size ≥ 12)
  let n := readWord data 0
  let p := readWord data 4
  let count := readWord data 8
  guard (n ≥ 2 ∧ p > 0 ∧ count > 0 ∧ count < n)
  guard (data.size = 12 + 4 * n * (p + count))
  let mut rows := #[]
  for i in [:n] do
    let mut row := #[]
    for j in [:p] do
      row := row.push (readWord data (12 + 4 * (i * p + j)))
    rows := rows.push row
  let mut hints := #[]
  for i in [:n] do
    let mut indices := #[]
    for j in [:count] do
      indices := indices.push (readWord data (12 + 4 * (n * p + i * count + j)))
    hints := hints.push indices.toList
  return (rows, count, hints)

private def decodeJson (input : Json) (useDot : Bool) : Option (Array DensityRow) := do
  let fields ← input.getArr?.toOption
  let rowJson ← fields[0]?
  let countJson ← fields[1]?
  let rows ← (fromJson? rowJson : Except String (Array (Array Nat))).toOption
  let count ← (fromJson? countJson : Except String Nat).toOption
  if fields.size == 2 then analyze rows count (2 ^ 128)
  else if fields.size == 3 then do
    let js ← fields[2]?
    let hints ← (fromJson? js : Except String (Array (List Nat))).toOption
    analyzeScreened rows count (2 ^ 128) hints useDot
  else none

/-- JSON compatibility and packed binary input use the same verified evaluator. -/
def main (args : List String) : IO UInt32 := do
  let useDot := !args.contains "--coordinate"
  let stdin ← IO.getStdin
  let scores ← if args.contains "--binary" then do
    let data ← stdin.readBinToEnd
    pure (do
      let (rows, count, hints) ← decodeBinary data
      analyzeScreened rows count (2 ^ 128) hints useDot)
    else do
      let .ok input := Json.parse (← stdin.readToEnd) | pure none
      pure (decodeJson input useDot)
  let some scores := scores
    | do
      IO.eprintln "Invalid candidate bank or neighborhood"
      return 1
  IO.println (toJson (scores.map encodeRow)).compress
  return 0
