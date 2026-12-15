import Delivery

/-! Two independent interpretations exercise the same entry theorem.
    Every example is checked by the kernel. -/
namespace Demonstration
open Delivery Artifact

/-- One signature rule parameterizes two different policies on the same request. -/
def pairRule {K V : Type} (allow : K → K → Bool) : Signature K V where
  names := ["left","right"]
  joint xs := match xs with
    | [x,y] => allow x.key y.key = true
    | _ => False
  test xs := match xs with
    | [x,y] => allow x.key y.key
    | _ => false
  correct xs := by split <;> simp

/-- Distinct source keys can have equal values. -/
def source : Table Nat Unit Nat := ⟨(), [(7,3),(12,3),(18,4)], by decide⟩

/-- The argument type in this example differs from the observed value. -/
def priced (k : Nat) (aliases : Bool) : Call (Table Nat Unit Nat) Nat (Unit × Nat) Nat Unit Nat :=
  ⟨Table.checker,source,(),(),(),[("left",7),("right",k)],
   pairRule (fun x y => aliases || x != y), fun x => ((),x)⟩

def twins : List (Slot Nat Nat Nat) := [⟨"left",7,0,3⟩,⟨"right",12,1,3⟩]
def aliasPair : List (Slot Nat Nat Nat) := [⟨"left",7,0,3⟩,⟨"right",7,0,3⟩]
def changed : List (Slot Nat Nat Nat) := [⟨"left",7,0,3⟩,⟨"right",12,0,3⟩]
def unequal : List (Slot Nat Nat Nat) := [⟨"left",7,0,3⟩,⟨"right",18,2,4⟩]

example : (priced 12 false).entry twins = some [3,3] := by decide
example : (priced 12 false).entry changed = none := by decide
example : (priced 12 false).entry aliasPair = none := by decide
example : (priced 7 true).entry aliasPair = some [3,3] := by decide
example : (priced 7 false).checked ((priced 7 false).observed aliasPair) = true := by decide
example : (priced 7 false).entry aliasPair = none := by decide
example : (priced 18 false).entry unequal = some [3,4] := by decide
example : (priced 18 false).entry unequal.reverse = none := by decide

/-- Deliberately unsound control. A passed check alone cannot fix a second projection. -/
def reversedEntry (ss : List (Slot Nat Nat Nat)) : Option (List Nat) :=
  ((priced 18 false).entry ss).map List.reverse
example : reversedEntry unequal = some [4,3] := by decide
example : reversedEntry unequal ≠ some (unequal.map Slot.arg) := by decide

/-- A stream query is keyed by start and length. Distinct keys can overlap. -/
def stream (start : Nat) (permit : Bool) :
    Call (List Nat) (Nat × Nat) (List Nat) Unit Unit (List Nat) :=
  ⟨Window.checker,[7,7,7,7],(),(),(),[("left",(0,2)),("right",(start,2))],
    pairRule (fun x y => permit || decide (x.1+x.2 ≤ y.1 ∨ y.1+y.2 ≤ x.1)), id⟩

def ranges (start : Nat) : List (Slot (Nat × Nat) Unit (List Nat)) :=
  [⟨"left",(0,2),(),[7,7]⟩,⟨"right",(start,2),(),[7,7]⟩]

example : (stream 1 false).checked ((stream 1 false).observed (ranges 1)) = true := by decide
example : (stream 1 false).entry (ranges 1) = none := by decide
example : (stream 2 false).entry (ranges 2) = some [[7,7],[7,7]] := by decide
example : (stream 1 true).entry (ranges 1) = some [[7,7],[7,7]] := by decide
end Demonstration

#print axioms Delivery.Call.entry_iff
#print axioms Delivery.Call.entry_sound
#print axioms Delivery.Call.rejected
#print axioms Delivery.Call.preparable
