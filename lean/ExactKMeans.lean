import Bami.Metrics.ExactKMeans
import Lean.Data.Json
open Lean Bami.Metrics.ExactKMeans

def main : IO UInt32 := do
  let .ok json := Json.parse (← (← IO.getStdin).readToEnd) | return 2
  let .ok fields := json.getArr? | return 2
  if fields.size != 3 then return 2
  let .ok rows := (fromJson? fields[0]! : Except String (Array (Array Nat))) | return 2
  let .ok labels := (fromJson? fields[1]! : Except String (Array Nat)) | return 2
  let .ok centers := (fromJson? fields[2]! : Except String (Array (Array Nat))) | return 2
  let some inertia := checkedInertia rows labels centers | return 1
  IO.println (toString inertia)
  return 0
