import Bami.Certification.Reference
import Lean.Data.Json

open Lean Bami.Certification.Reference

private def line (h : IO.FS.Stream) (α : Type) [FromJson α] : IO α := do
  let s ← h.getLine
  IO.ofExcept (Json.parse s >>= fromJson?)

def main : IO UInt32 := do
  let h ← IO.getStdin
  let rows ← (List.range 360).mapM fun _ => line h (List Nat)
  let table := rows.toArray
  let mut inputs := #[]
  let mut outputs := #[]
  for _ in [:1978] do
    let (key,members) ← line h (List Nat × List (List Nat))
    let [a,b,c,d] ← members.mapM (fun g => g.mapM (fun j => do
      let some row := table[j]? | throw (IO.userError "row")
      pure row)) | throw (IO.userError "groups")
    let (k,m,vals,words,sign,shortcut) ← line h
      (List Nat × List (List Nat) × List (Int × Nat) × List Nat × Int × Nat)
    unless vals.all (fun p => p.2 > 0) do throw (IO.userError "denominator")
    let exacts := vals.map fun p => Rat.divInt p.1 p.2
    inputs := inputs.push (Input.mk key members a b c d)
    outputs := outputs.push (Result.mk k m exacts words sign shortcut)
  unless (← h.getLine).isEmpty do throw (IO.userError "trailing input")
  if verify inputs.toList (some outputs.toList) then IO.println "true"; return 0
  else IO.println "false"; return 1
