import Bami.Metrics.ExactKMeans

open Bami.Metrics.ExactKMeans

/-- Little-endian words. The full packet length is checked before reading rows. -/
private def word (data : ByteArray) (index : Nat) : Nat :=
  let i := 4 * index
  data[i]!.toNat + 256 * data[i+1]!.toNat +
    65536 * data[i+2]!.toNat + 16777216 * data[i+3]!.toNat

private def matrix (data : ByteArray) (offset n p : Nat) : Array (Array Nat) := Id.run do
  let mut rows := Array.emptyWithCapacity n
  for i in [:n] do
    let mut row := Array.emptyWithCapacity p
    for j in [:p] do
      row := row.push (word data (offset + i*p + j))
    rows := rows.push row
  return rows

/-- BKM1, n, p, k, starts, one n×p matrix, then n labels and k×p centers
per start. Each task reads the immutable bank. Collect results in input
order and emit nothing until every start has passed. -/
private def checkBatch (data : ByteArray) : Option (Array Nat) := do
  guard (data.size ≥ 20 && word data 0 == 0x314D4B42)
  let n := word data 1
  let p := word data 2
  let k := word data 3
  let count := word data 4
  let stride := n + k*p
  guard (0 < k ∧ k ≤ n ∧ 0 < p ∧ 0 < count)
  guard (data.size = 4 * (5 + n*p + count*stride))
  let bank ← prepareBank (matrix data 5 n p)
  let tasks := (Array.range count).map fun start => Task.spawn fun _ =>
    let offset := 5 + n*p + start*stride
    let labels := (Array.range n).map fun i => word data (offset + i)
    bank.check labels (matrix data (offset + n) k p)
  tasks.mapM fun task => task.get

def main : IO UInt32 := do
  let data ← (← IO.getStdin).readBinToEnd
  let some scores := checkBatch data | return 1
  for score in scores do
    IO.println score
  return 0
