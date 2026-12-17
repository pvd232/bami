import Bami.Certification.Selection
import Lean.Data.Json

/-! Independent evaluation. Read the original binary32 words and labels, then
regroup each restart by label. The caller supplies only the pair inventory. -/
open Lean Bami.Certification.Selection

abbrev VectorRow := Array Int
abbrev Bank := Std.HashMap (Nat × Nat) (Nat × VectorRow)

private def bank (labels : Array Nat) (rows : Array (Array Nat)) : Option Bank := do
  guard (labels.size = 360 ∧ rows.size = 360)
  let mut table : Bank := {}
  for i in [:360] do
    let row ← rows[i]?
    guard (row.size = 2000)
    let label ← labels[i]?
    let key := (label, i / 30 + 1)
    let xs ← row.mapM units
    let (n, total) := table.getD key (0, Array.replicate 2000 0)
    table := table.insert key (n+1, Array.zipWith (· + ·) total xs)
  return table

private def dot (a b : VectorRow) : Int := Id.run do
  let mut sum := 0
  for x in a, y in b do sum := sum + x * y
  return sum

private def score (labels : Array Nat) (rows : Array (Array Nat))
    (pairs : List (Nat × Nat)) : Option Json := do
  let table ← bank labels rows
  let scale := table.toList.foldl (fun n p => Nat.lcm n p.2.1) 1
  let vectors := table.map fun _ p => p.2.map (· * ((scale / p.1 : Nat) : Int))
  let mut answer : Array Json := #[]
  for (a,b) in pairs do
    for r in [1:13] do
      let some ar := vectors[(a,r)]? | continue
      let some br := vectors[(b,r)]? | continue
      for s in [r+1:13] do
        let some ax := vectors[(a,s)]? | continue
        let some bx := vectors[(b,s)]? | continue
        let ns := numerators (dot ar ax) (dot br bx) (dot ar bx) (dot br ax)
        answer := answer.push (toJson ([a,b,r,s], ns.map toString))
  return toJson (toString (2 * (scale * 2^149)^2), answer)

def main : IO UInt32 := do
  let .ok input := Json.parse (← (← IO.getStdin).readToEnd) | return 2
  let .ok (labels,rows,pairs) := (fromJson? input :
    Except String (Array Nat × Array (Array Nat) × List (Nat × Nat))) | return 2
  let some result := score labels rows pairs | return 1
  IO.println result.compress
  return 0
