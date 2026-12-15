import Cosine

namespace Portable
/-- In units of 2^(-1074), the exact magnitude is on the u side of
    every midpoint with another legal code. Equality favors the even code.
    This specification quantifies over the entire encoding interval. -/
def nearest (a b u : Nat) : Prop :=
  let n := 4*a*2^2148
  0 < b ∧ u ≤ oneCode ∧
  (∀ v, v < u → let m := b * (units64 v + units64 u)^2;
                 m < n ∨ (m = n ∧ u % 2 = 0)) ∧
  (∀ v, u < v → v ≤ oneCode → let m := b * (units64 u + units64 v)^2;
                               n < m ∨ (n = m ∧ u % 2 = 0))

/-- The executable needs only the two immediate neighbors. -/
theorem nearest_iff (a b u : Nat) :
    Rounding.accepts units64 oneCode a b u = true ↔ nearest a b u := by
  simp only [Rounding.accepts, decide_eq_true_eq, nearest, Rounding.midpoint]
  constructor
  · rintro ⟨hb, htop, lo, hi⟩
    refine ⟨hb, htop, ?_, ?_⟩
    · intro v hv
      rw [show u - 1 + 1 = u by omega] at lo
      have le : b*(units64 v + units64 u)^2 ≤ b*(units64 (u-1) + units64 u)^2 := by
        apply Nat.mul_le_mul_left
        apply Nat.pow_le_pow_left
        apply Nat.add_le_add_right
        by_cases eq : v = u-1
        · exact Nat.le_of_eq (congrArg _ eq)
        exact Nat.le_of_lt (units64_strict (by omega))
      omega
    · intro v hv _
      have le : b*(units64 u + units64 (u+1))^2 ≤ b*(units64 u + units64 v)^2 := by
        apply Nat.mul_le_mul_left
        apply Nat.pow_le_pow_left
        apply Nat.add_le_add_left
        by_cases eq : u+1 = v
        · exact Nat.le_of_eq (congrArg _ eq)
        exact Nat.le_of_lt (units64_strict (by omega))
      omega
  · rintro ⟨hb, htop, lo, hi⟩
    refine ⟨hb, htop, ?_, ?_⟩
    · by_cases hz : u = 0
      · exact Or.inl hz
      right
      rw [show u - 1 + 1 = u by omega]
      exact lo _ (by omega)
    · by_cases last : u = oneCode
      · exact Or.inl last
      exact Or.inr (hi (u+1) (by omega) (by omega))

theorem numerical_iff (d : Int) (b w : Nat) :
    verdict d b (some w) = true ↔
    offset d ≤ w ∧ nearest (d.natAbs^2) b (w-offset d) := by
  rw [defined_iff, nearest_iff]
  exact ⟨fun h => ⟨h.1,h.2.2⟩, fun h => ⟨h.1,h.2.2.1,h.2⟩⟩

end Portable
#print axioms Portable.numerical_iff
