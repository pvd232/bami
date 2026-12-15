import Binary64
import Rounding
import Bounds

/-! A portable numerical profile, separate from BLAS cosine.
    Every finite binary32 value is an integer in units of 2^(-149).
    The scale cancels in cosine. Inputs come from one admitted ordered axis. -/
namespace Portable

def units32 (w : Nat) : Int :=
  let f : Nat := w % 2^23
  let e := (w / 2^23) % 256
  let n : Nat := if e = 0 then f else (2^23 + f) * 2^(e - 1)
  if w < 2^31 then (n : Int) else -(n : Int)

abbrev oneCode : Nat := 0x3ff0000000000000
def offset (d : Int) : Nat := if d < 0 then 2^63 else 0

/-- An undefined observation is required precisely for a zero denominator.
    A zero dot product with positive denominator has positive zero as its code. -/
def verdict (d : Int) (b : Nat) : Option Nat → Bool
  | none => decide (b = 0)
  | some w =>
    let m := w - offset d
    decide (offset d ≤ w) && decide (m ≤ oneCode) &&
      Rounding.accepts units64 oneCode (d.natAbs^2) b m

theorem defined_iff (d : Int) (b w : Nat) :
    verdict d b (some w) = true ↔
    offset d ≤ w ∧ (w - offset d) ≤ oneCode ∧
    Rounding.accepts units64 oneCode (d.natAbs^2) b (w - offset d) = true := by
  simp only [verdict, Bool.and_eq_true, decide_eq_true_eq, and_assoc]

theorem exists_result (d : Int) (b : Nat) : ∃ w, verdict d b w = true := by
  by_cases h : b = 0
  · exact ⟨none, by simp [verdict, h]⟩
  obtain ⟨u, ok⟩ := Rounding.exists_accepted units64 oneCode (d.natAbs^2) b (by omega)
  have bound : u ≤ oneCode := by
    simp only [Rounding.accepts, decide_eq_true_eq] at ok
    exact ok.2.1
  refine ⟨some (offset d + u), (defined_iff ..).mpr ?_⟩
  rw [Nat.add_sub_cancel_left]
  exact ⟨Nat.le_add_right .., bound, ok⟩

set_option exponentiation.threshold 2200 in
theorem zero_iff (d : Int) (w : Option Nat) : verdict d 0 w = true ↔ w = none := by
  cases w <;> simp [verdict, Rounding.accepts]

theorem unique_result (d : Int) (b : Nat) (u v : Option Nat)
    (hu : verdict d b u = true) (hv : verdict d b v = true) : u = v := by
  by_cases hb : b = 0
  · subst b
    exact ((zero_iff ..).mp hu).trans ((zero_iff ..).mp hv).symm
  cases u with
  | none => simp [verdict, hb] at hu
  | some x =>
    cases v with
    | none => simp [verdict, hb] at hv
    | some y =>
      obtain ⟨lx, _, ax⟩ := (defined_iff ..).mp hu
      obtain ⟨ly, _, ay⟩ := (defined_iff ..).mp hv
      have eq := Rounding.unique units64 oneCode (d.natAbs^2) b _ _
        (fun i _ => units64_strict (Nat.lt_succ_self i)) (by omega) ax ay
      congr 1
      omega

/-- The checker owns preparation of the exact input words. -/
structure Vector where
  entries : List Int
  normSq : Nat

def prepare (xs : List Nat) : Vector :=
  let vs := xs.map units32
  ⟨vs, (dot vs vs).natAbs⟩

def check (x y : Vector) (w : Option Nat) : Bool :=
  verdict (dot x.entries y.entries) (x.normSq * y.normSq) w

theorem exact_range {xs ys : List Nat} (h : xs.length = ys.length) :
    (dot (prepare xs).entries (prepare ys).entries).natAbs^2 ≤
      (prepare xs).normSq * (prepare ys).normSq :=
  bounded _ _ (by simpa [prepare] using h)

/-- Any two accepted proposals, regardless of their producers, agree exactly.
    The returned type distinguishes an undefined value from every bit pattern. -/
theorem parity (xs ys : List Nat) (u v : Option Nat)
    (hu : check (prepare xs) (prepare ys) u = true)
    (hv : check (prepare xs) (prepare ys) v = true) : u = v :=
  unique_result _ _ u v hu hv

theorem total (xs ys : List Nat) :
    ∃ w, check (prepare xs) (prepare ys) w = true :=
  exists_result _ _

end Portable
#print axioms Portable.exact_range
#print axioms Portable.total
#print axioms Portable.parity
