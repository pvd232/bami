import Std

namespace Portable

/-- Decode a nonnegative finite binary64 word in units of 2^(-1074).
    The exponent is unbounded outside that domain so the extension stays
    strictly increasing. The caller enforces the allowed range of words. -/
def units64 (u : Nat) : Nat :=
  let e := u / 2^52
  let f := u % 2^52
  if e = 0 then f else (2^52 + f) * 2^(e - 1)

@[simp] theorem units64_zero : units64 0 = 0 := by decide

set_option exponentiation.threshold 1100 in
@[simp] theorem units64_one : units64 0x3ff0000000000000 = 2^1074 := by decide

/-- Within an exponent the significand orders the values. Each exponent
    ends strictly below the start of the next, including the first normal. -/
theorem units64_strict {a b : Nat} (h : a < b) : units64 a < units64 b := by
  unfold units64
  dsimp only
  have ordered := Nat.div_le_div_right (c := 2^52) (Nat.le_of_lt h)
  by_cases same : a / 2^52 = b / 2^52
  · rw [same]
    have frac : a % 2^52 < b % 2^52 := by omega
    split
    · exact frac
    · exact Nat.mul_lt_mul_of_pos_right (Nat.add_lt_add_left frac _) (Nat.pow_pos (by decide))
  have positive : b / 2^52 ≠ 0 := by omega
  rw [if_neg positive]
  have bound : 2^52 * 2^(a / 2^52) ≤ (2^52 + b % 2^52) * 2^(b / 2^52 - 1) :=
    Nat.mul_le_mul (Nat.le_add_right ..) (Nat.pow_le_pow_right (by decide) (by omega))
  apply Nat.lt_of_lt_of_le _ bound
  split
  · rename_i hzero
    rw [hzero, Nat.pow_zero, Nat.mul_one]
    exact Nat.mod_lt _ (by decide)
  · rename_i hpos
    calc
      _ < (2^52 * 2) * 2^(a / 2^52 - 1) :=
        Nat.mul_lt_mul_of_pos_right (by omega) (Nat.pow_pos (by decide))
      _ = _ := by
        have hs : Nat.succ (a / 2^52 - 1) = a / 2^52 := by omega
        rw [Nat.mul_assoc, Nat.mul_comm 2 _, ← Nat.pow_succ, hs]

end Portable
