import Bami.Metrics.Cosine
import Bami.Certification.Selection
import Lean.Data.Json

/-! Exact common-target reconstruction error on signed binary32 coordinates.
The packed input contains one unsigned count followed by two aligned arrays of
little-endian binary32 words: target and prediction. No floating-point
reduction occurs in the checker. -/

open Lean Bami.Certification.Selection Bami.Metrics.Cosine

namespace Bami.CnmfFidelity

def readWord (data : ByteArray) (i : Nat) : Nat :=
  data[i]!.toNat + 256 * data[i+1]!.toNat +
    65536 * data[i+2]!.toNat + 16777216 * data[i+3]!.toNat

/-- Sum exact squared residuals in common units 2^-298. -/
def squaredResiduals (data : ByteArray) : Option (Nat × Nat) := do
  guard (data.size ≥ 4)
  let n := readWord data 0
  guard (n > 0 ∧ data.size = 4 + 8*n)
  let mut total := 0
  for i in [:n] do
    let x ← units (readWord data (4+4*i))
    let y ← units (readWord data (4+4*(n+i)))
    total := total + (x-y).natAbs^2
  return (total,n)

/-- Rational RMSE endpoints follow from the existing square certificate. -/
def bounds (total n scale : Nat) : Option Interval := do
  guard (n > 0 ∧ scale > 0)
  let a := total * scale^2
  let b := n * 2^298
  let k := Nat.sqrt (a / b)
  let last := if k*k*b == a then k else k+1
  return ⟨(k : Rat)/scale, (last : Rat)/scale⟩

theorem rmse_square_certificate (total n scale : Nat) (hn : 0 < n) :
    let a := total * scale^2
    let b := n * 2^298
    let k := Nat.sqrt (a / b)
    let last := if k*k*b == a then k else k+1
    k*k*b ≤ a ∧ a ≤ last*last*b := by
  exact square_certificate _ _ (Nat.mul_pos hn (by decide))

#guard bounds 0 1 (2^128) == some ⟨0,0⟩
#guard bounds (2^298) 1 (2^128) == some ⟨1,1⟩
#guard bounds 1 0 (2^128) == none

end Bami.CnmfFidelity

def main : IO UInt32 := do
  let data ← (← IO.getStdin).readBinToEnd
  let some (total,n) := Bami.CnmfFidelity.squaredResiduals data | return 1
  let some v := Bami.CnmfFidelity.bounds total n (2^128) | return 1
  IO.println (toJson [toString total, toString n, toString v.lower, toString v.upper]).compress
  return 0

