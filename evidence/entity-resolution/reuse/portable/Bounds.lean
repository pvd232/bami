import Std

namespace Portable

/-- Exact dot product of coordinates in a common integral scale. -/
def dot (x y : List Int) : Int := (List.zipWith (· * ·) x y).sum

private theorem sq_nonneg (a : Int) : 0 ≤ a * a := by
  rw [← Int.natAbs_mul_self]
  omega

theorem dot_nonneg (x : List Int) : 0 ≤ dot x x := by
  induction x with
  | nil => exact Int.le_refl 0
  | cons a xs ih => exact Int.add_nonneg (sq_nonneg a) ih

private theorem zero_dot (x y : List Int) (len : x.length = y.length)
    (zero : dot y y = 0) : dot x y = 0 := by
  induction x generalizing y with
  | nil => rfl
  | cons a xs ih =>
    cases y with
    | nil => simp at len
    | cons b ys =>
      change b * b + dot ys ys = 0 at zero
      have hb := sq_nonneg b
      have hy := dot_nonneg ys
      have hz : b * b = 0 := by omega
      have eb : b = 0 := (Int.mul_eq_zero.mp hz).elim id id
      change a * b + dot xs ys = 0
      rw [ih ys (Nat.succ.inj len) (by omega), eb, Int.mul_zero, Int.add_zero]

/-- The quadratic form is a sum of squares of t*x_i - u*y_i. -/
private theorem quadratic (x y : List Int) (len : x.length = y.length) (t u : Int) :
    0 ≤ dot x x * t * t - 2 * dot x y * t * u + dot y y * u * u := by
  induction x generalizing y with
  | nil => cases y <;> simp_all [dot]
  | cons a xs ih =>
    cases y with
    | nil => simp at len
    | cons b ys =>
      change 0 ≤ (a*a + dot xs xs) * t * t - 2 * (a*b + dot xs ys) * t * u +
        (b*b + dot ys ys) * u * u
      have inc := Int.add_nonneg (sq_nonneg (a*t - b*u)) (ih ys (Nat.succ.inj len))
      grind

/-- Integral Cauchy–Schwarz, including empty vectors and zero norms. -/
theorem bounded (x y : List Int) (len : x.length = y.length) :
    (dot x y).natAbs ^ 2 ≤ (dot x x).natAbs * (dot y y).natAbs := by
  by_cases h : dot y y = 0
  · simp [zero_dot x y len h, h]
  have positive : 0 < dot y y := by have := dot_nonneg y; omega
  apply Int.ofNat_le.mp
  rw [Nat.pow_two, Int.natAbs_mul_self, Int.natCast_mul, Int.natAbs_of_nonneg (dot_nonneg x),
    Int.natAbs_of_nonneg (dot_nonneg y)]
  apply Int.le_of_mul_le_mul_right _ positive
  have q := quadratic x y len (dot y y) (dot x y)
  grind

end Portable
