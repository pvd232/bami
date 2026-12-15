import Bami.Certification.Selection
import Lean.Data.Json

open Lean Bami.Certification.Selection

-- Each row is named by its flat index in the independently decoded source table.
-- An unchanged table travels once. A changed submission carries its own table.
private def readSource (j : Json) : Except String Source := do
  let [identity, genes, labels, payloads] := (← j.getArr?).toList | throw "source shape"
  let labels : Array Nat ← fromJson? labels
  let payloads : Array String ← fromJson? payloads
  unless labels.size == 360 && payloads.size == 360 do throw "row count"
  let rows := (List.range 360).map fun i =>
    Row.mk (i / 30 + 1) (i % 30) labels[i]! payloads[i]!
  return ⟨← identity.getStr?, ← fromJson? genes, rows⟩

private def readEntry (rows : Array Row) (j : Json) : Except String Entry := do
  let [key, groups] := (← j.getArr?).toList | throw "entry shape"
  let [a,b,r,s] ← (fromJson? key : Except String (List Nat)) | throw "key shape"
  let indices : List (List Nat) ← fromJson? groups
  let members ← indices.mapM fun group => group.mapM fun i => do
    let some row := rows[i]? | throw "invalid source position"
    pure row
  return (⟨a,b,r,s⟩, members)

private def replay (j : Json) : Except String Bool := do
  let [original,pairs,submission,entries] := (← j.getArr?).toList | throw "request shape"
  let src ← readSource original
  let pairs : List (Nat × Nat) ← fromJson? pairs
  let decode : Except String (Source × List Entry) := do
    let proposed ← if submission == .null then pure src else readSource submission
    let rows := proposed.rows.toArray
    let entries ← (← entries.getArr?).toList.mapM (readEntry rows)
    return (proposed,entries)
  return check src (domain pairs 12) decode.toOption

def main : IO UInt32 := do
  let input ← (← IO.getStdin).readToEnd
  match Json.parse input >>= replay with
  | .ok true => IO.println "true"; return 0
  | .ok false => IO.println "false"; return 1
  | .error e => IO.eprintln e; return 2
