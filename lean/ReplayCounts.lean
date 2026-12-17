import Bami.Certification.Selection
import Lean.Data.Json

open Lean Bami.Certification.Selection
set_option synthInstance.maxSize 2048

private def readLine (h : IO.FS.Stream) (α : Type) [FromJson α] : IO α := do
  IO.ofExcept (Json.parse (← h.getLine) >>= fromJson?)

private def readWorker (h : IO.FS.Stream) : IO Worker := do
  let (pid,trace,speed) ← readLine h (Nat × String × Bool)
  let counts ← readLine h (List (String × Nat × Nat))
  let reported ← readLine h (List (Nat × Nat × Nat))
  let raw ← readLine h (List (Nat × Nat × Positions × String))
  let events ← raw.mapM fun (origin,seq,group,name) => do
    let action ← match name with
      | "resident" => pure Action.resident
      | "retry" => pure Action.retry
      | "spill" => pure Action.spill
      | "restore" => pure Action.restore
      | _ => throw (IO.userError "action")
    pure (Event.mk origin seq group action)
  let graphs ← modes.mapM fun _ => do
    let control ← readLine h String
    let calls ← readLine h (List (List Nat × List Positions))
    let means ← readLine h (Array Node)
    let dots ← readLine h (Array (Nat × Nat))
    let roots ← readLine h (List (List Nat))
    return IndexedGraph.mk control calls means dots roots
  return ⟨pid,trace,graphs,counts,events,speed,reported⟩

private def replay : IO Bool := do
  let h ← IO.getStdin
  let labels ← readLine h (List Nat)
  let pairs ← readLine h (List (Nat × Nat))
  unless labels.length == 360 && pairs.length == 51 do return false
  let rows := labels.zipIdx.map fun (label,i) => Row.mk (i/30+1) (i%30) label ""
  let a ← readWorker h
  let b ← readWorker h
  unless (← h.getLine).isEmpty do return false
  return panelDecision rows pairs (some (a,b))

def main : IO UInt32 := do
  let accepted ← try replay catch _ => pure false
  IO.println accepted
  return if accepted then 0 else 1
