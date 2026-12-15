import Std

/-! Nearest-even rounding of a nonnegative cosine magnitude sqrt(A/B).
    A code i denotes f i times 2^(-1074). Squaring is order preserving on
    magnitudes, so the test uses only exact natural-number arithmetic. -/
namespace Rounding

/-- Cross-multiplied square of the midpoint between codes i and i+1. -/
def midpoint (f : Nat → Nat) (B i : Nat) : Nat :=
  B * (f i + f (i + 1)) ^ 2

/-- Zero has no lower neighbor. The last code has no upper neighbor.
    At either exact midpoint only the even code can claim the tie. -/
def accepts (f : Nat → Nat) (top A B u : Nat) : Bool :=
  let n := 4 * A * 2^2148
  let m := midpoint f B
  decide (0 < B ∧ u ≤ top ∧
    (u = 0 ∨ m (u-1) < n ∨ (m (u-1) = n ∧ u % 2 = 0)) ∧
    (u = top ∨ n < m u ∨ (n = m u ∧ u % 2 = 0)))

private theorem increasing {f : Nat → Nat} {top i j : Nat}
    (inc : ∀ k, k < top → f k < f (k+1)) (lt : i < j) (hi : j ≤ top) :
    f i < f j := by
  induction lt with
  | refl => exact inc i hi
  | @step k _ ih =>
    exact Nat.lt_trans (ih (by omega)) (inc k hi)

theorem midpoint_lt {f : Nat → Nat} {top B i j : Nat}
    (inc : ∀ k, k < top → f k < f (k+1)) (pos : 0 < B)
    (lt : i < j) (hi : j < top) :
    midpoint f B i < midpoint f B j := by
  apply Nat.mul_lt_mul_of_pos_left _ pos
  apply Nat.pow_lt_pow_left _ (by decide)
  exact Nat.add_lt_add (increasing inc lt (by omega))
    (increasing inc (by omega) (by omega))

private theorem exclude_larger {f : Nat → Nat} {top A B u v : Nat}
    (inc : ∀ i, i < top → f i < f (i+1)) (pos : 0 < B)
    (hu : accepts f top A B u = true) (hv : accepts f top A B v = true) :
    ¬ u < v := by
  intro lt
  simp only [accepts, decide_eq_true_eq] at hu hv
  by_cases adjacent : v - 1 = u
  · rw [adjacent] at hv
    omega
  · have gap := midpoint_lt (i := u) (j := v-1) inc pos (by omega) (by omega)
    omega

/-- Equal accepted magnitudes have identical codes, including endpoint ties. -/
theorem unique (f : Nat → Nat) (top A B u v : Nat)
    (inc : ∀ i, i < top → f i < f (i+1)) (pos : 0 < B)
    (hu : accepts f top A B u = true) (hv : accepts f top A B v = true) :
    u = v :=
  Nat.le_antisymm (Nat.le_of_not_lt (exclude_larger inc pos hv hu))
    (Nat.le_of_not_lt (exclude_larger inc pos hu hv))

/-- Extend the code range one endpoint at a time. If the old winner now
    fails the new upper guard, the next code passes its lower guard. -/
theorem exists_accepted (f : Nat → Nat) (top A B : Nat) (pos : 0 < B) :
    ∃ u, accepts f top A B u = true := by
  induction top with
  | zero =>
    refine ⟨0, ?_⟩
    simp only [accepts, decide_eq_true_eq, true_or, and_true, pos, Nat.le_refl]
  | succ top ih =>
    obtain ⟨u, hu⟩ := ih
    by_cases keep : accepts f (top+1) A B u = true
    · exact ⟨u, keep⟩
    · refine ⟨top + 1, ?_⟩
      simp only [accepts, decide_eq_true_eq, Nat.add_sub_cancel,
        true_or, and_true] at hu keep ⊢
      by_cases last : u = top
      · subst u
        omega
      · omega

end Rounding
