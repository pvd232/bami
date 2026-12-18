import Bami.Metrics.CellRetention
import Lean

/-! Export the exact row decisions once. The Python compiler uses the same
    order for its two inputs and accepts only means of pointwise predicates. -/
open Bami.Metrics.CellRetention

namespace CellRetentionExport

structure Decisions where
  ff : Bool
  ft : Bool
  tf : Bool
  tt : Bool
  deriving Lean.ToJson

def tabulate (p : Cell → Bool) : Decisions :=
  ⟨p ⟨false, false⟩, p ⟨false, true⟩, p ⟨true, false⟩, p ⟨true, true⟩⟩

def applyRow (d : Decisions) (c : Cell) : Bool :=
  match c.isControl, c.passesQC with
  | false, false => d.ff
  | false, true  => d.ft
  | true, false  => d.tf
  | true, true   => d.tt

theorem lookup_correct (p : Cell → Bool) : applyRow (tabulate p) = p := by
  funext c
  rcases c with ⟨a,b⟩
  cases a <;> cases b <;> rfl

def means (tables : List Decisions) (cells : List Cell) : Option (Rat × Rat) :=
  match tables with
  | [a, b] =>
    if cells.length = 0 then none
    else some (fraction (cells.filter (applyRow a)).length cells.length,
               fraction (cells.filter (applyRow b)).length cells.length)
  | _ => none

/-- The ordered list sent to VIPER carries its own correctness proof. -/
structure VerifiedRates where
  tables : List Decisions
  pair : tables.length = 2
  agrees : ∀ cells, means tables cells = rates cells

def checked : VerifiedRates where
  tables := [tabulate keep, tabulate reject]
  pair := rfl
  agrees := by
    intro cells
    simp only [rates_correct, means, lookup_correct, kept, rejected]

/-- The public theorem refers to the exact list used by the serializer. -/
theorem matches_rates (cells : List Cell) :
    means checked.tables cells = rates cells :=
  checked.agrees cells

open Lean in
run_cmd do
  for name in [``matches_rates, ``rates_correct] do
    for ax in ← collectAxioms name do
      unless [``propext, ``Classical.choice, ``Quot.sound].contains ax do
        throwError "unexpected axiom {ax} in {name}"

end CellRetentionExport

open CellRetentionExport Lean

def main : IO Unit := do
  let description := Json.mkObj [
    ("definition", toJson (toString ``rates)),
    ("theorem", toJson (toString ``matches_rates)),
    ("inputs", toJson ["is_control", "passes_qc"]),
    ("fields", toJson ["retention", "exclusion"]),
    ("tables", toJson checked.tables)]
  IO.println description.compress
