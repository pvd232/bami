import Bami.Certification.Reference
import Bami.Certification.Selection
import Init.Data.Nat.Sqrt.Lemmas

/-!
A cosine can be irrational. Keep inclusive rational bounds through every
average and subtraction. Only the reported result gets a binary64 encoding.
-/
namespace Bami.Metrics.Cosine

open Bami.Certification

structure Interval where
  lower : Rat
  upper : Rat
  deriving Repr, DecidableEq, Inhabited

def Interval.contains (x : Interval) (q : Rat) : Prop :=
  x.lower ≤ q ∧ q ≤ x.upper

def add (x y : Interval) : Interval :=
  ⟨x.lower + y.lower, x.upper + y.upper⟩

/-- The smallest difference uses the largest possible subtrahend. -/
def subtract (x y : Interval) : Interval :=
  ⟨x.lower - y.upper, x.upper - y.lower⟩

def divide (x : Interval) (n : Nat) : Interval :=
  ⟨x.lower / n, x.upper / n⟩

def mean (xs : List Interval) : Option Interval := do
  guard (!xs.isEmpty)
  return divide (xs.foldl add ⟨0, 0⟩) xs.length

theorem add_contains {x y : Interval} {p q : Rat}
    (hx : x.contains p) (hy : y.contains q) : (add x y).contains (p + q) := by
  simp only [Interval.contains, add] at *
  grind

theorem subtract_contains {x y : Interval} {p q : Rat}
    (hx : x.contains p) (hy : y.contains q) : (subtract x y).contains (p - q) := by
  simp only [Interval.contains, subtract] at *
  grind

theorem divide_contains {x : Interval} {p : Rat} (hx : x.contains p)
    {n : Nat} (hn : 0 < n) : (divide x n).contains (p / n) := by
  have pos := Rat.natCast_pos.mpr hn
  have hi : 0 ≤ (n : Rat)⁻¹ := Rat.le_of_lt (Rat.inv_pos.mpr pos)
  simp only [Interval.contains, divide, Rat.div_def]
  exact ⟨Rat.mul_le_mul_of_nonneg_right hx.1 hi, Rat.mul_le_mul_of_nonneg_right hx.2 hi⟩

/-- Addition preserves enclosure for any number of aligned values. -/
theorem sum_contains (xs : List Interval) (qs : List Rat)
    (h : Reference.Aligned Interval.contains xs qs) (acc : Interval) (q : Rat)
    (ha : acc.contains q) : (xs.foldl add acc).contains (qs.foldl (· + ·) q) := by
  induction xs generalizing qs acc q with
  | nil => cases qs <;> simp [Reference.Aligned] at h <;> exact ha
  | cons x xs ih =>
    cases qs with
    | nil => contradiction
    | cons p ps => exact ih _ h.2 _ _ (add_contains ha h.1)

/-- Average the enclosed values with the same denominator as the observations. -/
theorem mean_contains {xs : List Interval} {qs : List Rat} {x : Interval}
    (h : Reference.Aligned Interval.contains xs qs) (hm : mean xs = some x) :
    x.contains (qs.foldl (· + ·) 0 / xs.length) := by
  cases xs with
  | nil =>
    change (none : Option Interval) = some x at hm
    contradiction
  | cons head tail =>
    have total := sum_contains _ _ h ⟨0, 0⟩ 0 (by simp [Interval.contains])
    have he : divide ((head :: tail).foldl add ⟨0, 0⟩) (head :: tail).length = x :=
      Option.some.inj hm
    rw [← he]
    exact divide_contains total (by simp)

/-- k is the largest integer whose square times b fits below a. -/
theorem sqrt_bounds (a b : Nat) (hb : 0 < b) :
    let k := Nat.sqrt (a / b)
    k * k * b ≤ a ∧ a < (k + 1) * (k + 1) * b := by
  exact ⟨(Nat.le_div_iff_mul_le hb).mp (Nat.sqrt_le _),
         (Nat.div_lt_iff_lt_mul hb).mp (Nat.lt_succ_sqrt _)⟩

/-- Multiplying through by the squared norms eliminates all radicals.
    A perfect square needs no extra unit at the upper endpoint. -/
theorem square_certificate (a b : Nat) (hb : 0 < b) :
    let k := Nat.sqrt (a / b)
    let last := if k * k * b == a then k else k + 1
    k * k * b ≤ a ∧ a ≤ last * last * b := by
  have h := sqrt_bounds a b hb
  dsimp only
  split
  · rename_i he
    exact ⟨h.1, Nat.le_of_eq (eq_of_beq he).symm⟩
  · exact ⟨h.1, Nat.le_of_lt h.2⟩

/-- Enclose d / sqrt(b) on a grid of spacing 1/scale. A perfect square
    gives a singleton. Reject zero norms and impossible dot products. -/
def enclose (scale : Nat) (d : Int) (b : Nat) : Option Interval := do
  guard (scale > 0 ∧ b > 0 ∧ d.natAbs ^ 2 ≤ b)
  let a := (d.natAbs * scale) ^ 2
  let k := Nat.sqrt (a / b)
  let last := if k * k * b == a then k else k + 1
  let lo := (k : Rat) / scale
  let hi := (last : Rat) / scale
  return if d < 0 then ⟨-hi, -lo⟩ else ⟨lo, hi⟩

/-- A zero crossing needs more precision, while an exact tie is decisive. -/
def sign (x : Interval) : Option Int :=
  if x.lower > 0 then some 1
  else if x.upper < 0 then some (-1)
  else if x.lower = 0 ∧ x.upper = 0 then some 0
  else none

theorem sign_sound {x : Interval} {q : Rat} {s : Int}
    (hq : x.contains q) (hs : sign x = some s) : Reference.classify q = s := by
  unfold Interval.contains at hq
  unfold sign at hs
  unfold Reference.classify
  grind

set_option exponentiation.threshold 2048

/-- Propose the nearest binary64 code using integer arithmetic. The independent
    rounding-cell predicate below checks the proposal against both endpoints. -/
private def propose (q : Rat) : Nat :=
  let scaled := q.num.natAbs <<< 1074
  let shift := (scaled / q.den).log2 - 52
  let unit := q.den <<< shift
  let m := scaled / unit
  let twice := 2 * (scaled % unit)
  let up := twice > unit || (twice == unit && m % 2 == 1)
  let magnitude := (shift <<< 52) + m + (if up then 1 else 0)
  if q < 0 then 2^63 + magnitude else magnitude

def rounded (x : Interval) : Option Nat :=
  let w := propose x.lower
  if x.lower ≤ x.upper ∧ Reference.cell x.lower w ∧ Reference.cell x.upper w
  then some w else none

theorem rounded_agreement {x : Interval} {w : Nat} (h : rounded x = some w) :
    Reference.cell x.lower w ∧ Reference.cell x.upper w := by
  simp only [rounded] at h
  split at h
  · cases h
    rename_i ok
    exact ok.2
  · contradiction

#guard enclose 128 0 0 == none
#guard enclose 128 (-3) 9 == some ⟨-1, -1⟩
#guard enclose 128 0 1 == some ⟨0, 0⟩
#guard enclose 8 1 2 == some ⟨5/8, 6/8⟩
#guard rounded ⟨1, 1⟩ == some 0x3ff0000000000000
#guard rounded ⟨0, 1⟩ == none
#guard sign ⟨-1, 1⟩ == none
#guard sign ⟨0, 0⟩ == some 0
#guard mean [] == none
#guard mean [⟨0, 0⟩, ⟨1, 1⟩] == some ⟨1/2, 1/2⟩

end Bami.Metrics.Cosine

