import Bami.GeneCatalog

namespace Bami.GenePartitions

/-- Each position names exactly one row of the authenticated catalog. -/
inductive Split where
  | fit | tune | hold
  deriving DecidableEq

abbrev Assignment (n : Nat) := Fin n → Split

/-- TxPert validation and test sets live on catalog rows after symbol lookup.
    Both the released training rows and omitted interventions default to FIT. -/
def assign (tune hold : Fin n → Bool) : Assignment n :=
  fun i => if hold i then .hold else if tune i then .tune else .fit

theorem fit_iff (t h : Fin n → Bool) (i : Fin n) :
    assign t h i = .fit ↔ t i = false ∧ h i = false := by
  cases ht : t i <;> cases hh : h i <;> simp [assign, ht, hh]

theorem hold_iff (t h : Fin n → Bool) (i : Fin n) :
    assign t h i = .hold ↔ h i = true := by
  cases ht : t i <;> cases hh : h i <;> simp [assign, ht, hh]

theorem tune_iff (t h : Fin n → Bool)
    (disjoint : ∀ i, t i = true → h i = false) (i : Fin n) :
    assign t h i = .tune ↔ t i = true := by
  cases ht : t i with
  | false => cases hh : h i <;> simp [assign, ht, hh]
  | true => simp [assign, disjoint i ht, ht]

/-- Membership covers the entire axis. Any two labels for a row agree. -/
theorem exactly_one (p : Assignment n) (i : Fin n) :
    ∃ s, p i = s ∧ ∀ r, p i = r → r = s :=
  ⟨p i, rfl, fun _ e => e.symm⟩

def encode : Split → UInt8
  | .fit => 0
  | .tune => 1
  | .hold => 2

def decode (b : UInt8) : Option Split :=
  if b = 0 then some .fit else if b = 1 then some .tune
  else if b = 2 then some .hold else none

theorem roundtrip (s : Split) : decode (encode s) = some s := by
  cases s <;> decide

/-- For a fixed catalog, equal byte vectors determine identical partitions. -/
theorem sufficient (p q : Assignment n)
    (same : ∀ i, encode (p i) = encode (q i)) : p = q := by
  funext i
  have e := congrArg decode (same i)
  simpa only [roundtrip, Option.some.injEq] using e

/-- Selection is a stable filter, so the model axes preserve catalog order. -/
theorem catalog_order (p : Assignment n) (s : Split) :
    ((List.finRange n).filter (fun i => decide (p i = s))).Sublist
      (List.finRange n) :=
  List.filter_sublist

end Bami.GenePartitions
