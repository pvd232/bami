import Bami.Solvers
import Portable.Binary32
import Portable.Encoder

/-!
Independent NNLS witness replay. The producer uses a restricted Gram solve.
Here we evaluate the full residual in observation space with integer arithmetic.
All input words share the scale 2^(-149). Multiplying the gradient by the
positive common denominator and 2^298 preserves its sign and its zeros.
-/
namespace Bami.ExactNNLS

/-- Acceptance includes the precise rounding contract used by VIPER. -/
def coordinate (z d g : Int) (word : Nat) : Bool :=
  decide (0 < d ∧ 0 ≤ z ∧ 0 ≤ g ∧ z * g = 0) &&
    Portable.Binary64.accepts (Rat.divInt z d) word

theorem coordinate_sound (z d g : Int) (word : Nat)
    (ok : coordinate z d g word = true) :
    (0 < d ∧ 0 ≤ z ∧ 0 ≤ g ∧ z * g = 0) ∧
    Portable.Binary64.encode (Rat.divInt z d) = some word := by
  simpa [coordinate, Portable.Binary64.encode_correct] using ok

/-- Each line is an array of base-ten integers. Require an exact width. -/
def readInts (input : IO.FS.Stream) (width : Nat) : IO (Array Int) := do
  let fields := (← input.getLine).trimAscii.toString.splitOn " "
  unless fields.length == width do throw <| IO.userError "wrong witness width"
  fields.toArray.mapM fun s => do
    let some v := s.toInt? | throw <| IO.userError "invalid integer"
    return v

/-- Only nonnegative finite binary32 magnitudes are admissible. -/
def decode (input : IO.FS.Stream) (width : Nat) : IO (Array Int) := do
  (← readInts input width).mapM fun w => do
    unless 0 ≤ w ∧ w < 0x7f800000 do throw <| IO.userError "invalid binary32"
    return Portable.units32 w.toNat

/-- Columns are programs. Compute Dᵀ(Dz - dx) without using the producer's Gram. -/
def checkRow (cols : Array (Array Int)) (x cert : Array Int) : Bool := Id.run do
  let k := cols.size
  let d := cert[0]!
  let mut r := x.map fun v => -d * v
  for j in [:k] do
    let z := cert[j+1]!
    if z != 0 then
      let col := cols[j]!
      for i in [:x.size] do
        r := r.modify i fun v => v + z * col[i]!
  for j in [:k] do
    let col := cols[j]!
    let mut g := 0
    for i in [:x.size] do
      g := g + col[i]! * r[i]!
    let word := cert[k+1+j]!
    unless word ≥ 0 && coordinate cert[j+1]! d g word.toNat do return false
  return true

end Bami.ExactNNLS

open Bami.ExactNNLS

/-- The caller supplies the actual decoder and cell words independently of GMP.
A final count and EOF prevent acceptance of a truncated batch. -/
def main : IO Unit := do
  let input ← IO.getStdin
  let shape ← readInts input 3
  let p := shape[0]!.toNat
  let k := shape[1]!.toNat
  let n := shape[2]!.toNat
  unless p ≥ k ∧ k > 0 ∧ n > 0 do throw <| IO.userError "invalid dimensions"
  let mut cols := #[]
  for _ in [:k] do cols := cols.push (← decode input p)
  for i in [:n] do
    let x ← decode input p
    let cert ← readInts input (1 + 2*k)
    unless checkRow cols x cert do throw <| IO.userError s!"rejected row {i}"
  unless (← input.getLine).isEmpty do throw <| IO.userError "trailing data"
  IO.println s!"accepted {n}"
