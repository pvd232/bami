import Bami.Metrics.Cosine
import Lean.Data.Json

/-! Exact factorial contrasts for ordered arms l0g0s0 through l1g1s1.
Bit 4 identifies library normalization, bit 2 log1p, bit 1 SD scaling.
All arithmetic uses rational interval endpoints. -/

open Lean Bami.Metrics.Cosine

namespace Bami.CnmfFactorial

def pop (n : Nat) : Nat :=
  (List.range 3).countP (fun k => (n / 2^k) % 2 == 1)

/-- E_U = 2^(-(3-|U|)) sum_x (-1)^(|U|-|x ∩ U|) m_x. -/
def contrast (values : Array Interval) (mask : Nat) : Option Interval := do
  guard (values.size = 8 ∧ mask > 0 ∧ mask < 8)
  guard (values.all (fun v => v.lower ≤ v.upper))
  let mut total : Interval := ⟨0, 0⟩
  for arm in [:8] do
    let v ← values[arm]?
    let parity := (pop mask - pop (arm &&& mask)) % 2
    total := if parity = 0 then add total v else subtract total v
  return divide total (2^(3 - pop mask))

private def decode (words : Array Int) : Option Interval := do
  guard (words.size = 4 ∧ words[1]! > 0 ∧ words[3]! > 0)
  let lo : Rat := (words[0]! : Rat) / (words[1]! : Rat)
  let hi : Rat := (words[2]! : Rat) / (words[3]! : Rat)
  guard (lo ≤ hi)
  return ⟨lo, hi⟩

def allContrasts (rows : Array (Array Int)) : Option (Array Json) := do
  let values ← rows.mapM decode
  let mut effects := #[]
  for mask in [1:8] do
    let v ← contrast values mask
    effects := effects.push (toJson [toString v.lower, toString v.upper])
  return effects

#guard contrast (Array.replicate 8 ⟨7,7⟩) 7 == some ⟨0,0⟩
#guard contrast (#[0,0,0,0,1,1,1,1].map (fun x : Rat => (⟨x,x⟩ : Interval))) 4 == some ⟨1,1⟩
#guard contrast (#[0,0,0,0,0,0,0,1].map (fun x : Rat => (⟨x,x⟩ : Interval))) 7 == some ⟨1,1⟩

end Bami.CnmfFactorial

def main : IO UInt32 := do
  let .ok json := Json.parse (← (← IO.getStdin).readToEnd) | return 2
  let .ok rows := (fromJson? json : Except String (Array (Array Int))) | return 2
  let some effects := Bami.CnmfFactorial.allContrasts rows | return 1
  IO.println (toJson effects).compress
  return 0
