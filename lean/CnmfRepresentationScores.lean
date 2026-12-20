import Bami.Metrics.RestartSimilarity
import Lean.Data.Json

/-! Independent replay of every eligible restart swap, including density-excluded
occurrences. Label 30 is the exclusion sentinel. Inputs use original binary32 words.
The exact pair grid is shared across all arms and both coverage policies. -/
open Lean Bami.Metrics.Cosine Bami.Certification

private def dot (a b : Array Int) : Int := Id.run do
  let mut acc := 0
  for x in a, y in b do
    acc := acc + x*y
  return acc

private def intervalJson (v : Interval) : Json :=
  toJson [toString v.lower, toString v.upper]

/-- Project two exact integer channels to the signed original coordinates. -/
private def signedProject (width : Nat) (row : Array Int) : Array Int :=
  (List.range width).toArray.map fun i => row[i]! - row[i + width]!

example : signedProject 2 #[5, 0, 1, 4] = #[4, -4] := by native_decide

private def grid (rows : Array (Array Nat)) (signed : Bool) : Option (Array Interval) := do
  let width := rows[0]!.size
  guard (rows.size = 360 ∧ (width = 2000 ∨ width = 4000) ∧
    rows.all (fun row => row.size = width))
  if signed then guard (width = 4000)
  let data ← rows.mapM (fun row => row.mapM Selection.units)
  let data := if signed then data.map (signedProject 2000) else data
  let norms := data.map (fun row => (dot row row).natAbs)
  guard (norms.all (· > 0))
  let mut g := Array.replicate (360*360) (⟨0,0⟩ : Interval)
  for i in [:360] do
    for j in [((i/30+1)*30):360] do
      let v ← enclose (2^128) (dot data[i]! data[j]!) (norms[i]! * norms[j]!)
      g := g.set! (i*360+j) v
      g := g.set! (j*360+i) v
  return g

private def group (g : Array Interval) (a b : List Nat) : Option Interval :=
  mean (a.flatMap fun i => b.map fun j => g[i*360+j]!)

private def verifyMask (bounds : Array (Array Nat)) (threshold : Array Nat)
    (labels : Array Nat) : Bool := Id.run do
  if bounds.size != 360 || labels.size != 360 || threshold.size != 2 then return false
  let t := (threshold[0]! : Rat) / threshold[1]!
  if threshold[1]! == 0 then return false
  for i in [:360] do
    let b := bounds[i]!
    if b.size != 4 || b[1]! == 0 || b[3]! == 0 || labels[i]! > 30 then return false
    let lo := (b[0]! : Rat) / b[1]!
    let hi := (b[2]! : Rat) / b[3]!
    if lo > hi then return false
    if threshold[0]! == 0 then
      if labels[i]! == 30 then return false
    else if hi < t then
      if labels[i]! == 30 then return false
    else if lo ≥ t then
      if labels[i]! != 30 then return false
    else return false
  return true

private def analyze (g : Array Interval) (labels : Array Nat) : Option Json := do
  guard (labels.size = 360)
  let groups := (List.range 30).toArray.map fun a =>
    (List.range 12).toArray.map fun r =>
      (List.range' (r*30) 30).filter fun i => labels[i]! == a
  let counts := groups.map fun rs => (rs.filter fun xs => !xs.isEmpty).size
  guard (counts.all (· > 0))
  let retained := (List.range 30).filter fun a => 10 * counts[a]! ≥ 84
  let mut within := Array.replicate (30*12*12) (⟨0,0⟩ : Interval)
  let mut consistency : Array Json := #[]
  for a in [:30] do
    let mut vals := []
    for r in [:12] do
      for s in [r+1:12] do
        let ar := groups[a]![r]!
        let as' := groups[a]![s]!
        if !ar.isEmpty && !as'.isEmpty then
          let v ← group g ar as'
          within := within.set! (a*144+r*12+s) v
          vals := v :: vals
    match mean vals with
    | some score => consistency := consistency.push (intervalJson score)
    | none => consistency := consistency.push Json.null
  let mut entries : Array Json := #[]
  for a in [:30] do
    for b in [a+1:30] do
      for r in [:12] do
        let ar := groups[a]![r]!
        let br := groups[b]![r]!
        if ar.isEmpty || br.isEmpty then continue
        for s in [r+1:12] do
          let as' := groups[a]![s]!
          let bs := groups[b]![s]!
          if as'.isEmpty || bs.isEmpty then continue
          let ab ← group g ar bs
          let ba ← group g br as'
          let aa := within[a*144+r*12+s]!
          let bb := within[b*144+r*12+s]!
          let gap := subtract (divide (add aa bb) 2) (divide (add ab ba) 2)
          let direction := sign gap
          entries := entries.push (Json.mkObj [("key", toJson [a,b,r,s]),
            ("gap", intervalJson gap), ("sign", toJson direction)])
  return Json.mkObj [("counts", toJson counts), ("retained", toJson retained),
    ("consistency", toJson consistency), ("entries", toJson entries)]

def main (args : List String) : IO UInt32 := do
  if args != [] && args != ["signed"] then return 2
  let signed := args == ["signed"]
  let .ok input := Json.parse (← (← IO.getStdin).readToEnd) | return 2
  let .ok (rows, bounds, thresholds, labels) := (fromJson? input :
      Except String (Array (Array Nat) × Array (Array Nat) × Array (Array Nat) × Array (Array Nat))) | return 2
  if thresholds.size == 0 || labels.size != thresholds.size then return 2
  for i in [:thresholds.size] do
    if !verifyMask bounds thresholds[i]! labels[i]! then
      IO.eprintln "Invalid density mask"
      return 1
  IO.eprintln "Density masks replayed; building exact cross-restart cosine grid"
  let some g := grid rows signed | return 1
  let mut reports := #[]
  for i in [:thresholds.size] do
    let some report := analyze g labels[i]! | return 1
    reports := reports.push report
    IO.eprintln s!"Replayed arm {i+1}/{thresholds.size}"
  IO.println (toJson reports).compress
  return 0
