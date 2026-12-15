import Cosine
import Profiles.ControlFit

namespace Portable
open Profiles.ControlFit

/-- Bind the numeric check to both successful VIPER resolutions. -/
def certified (a : Bank) (left right : Nat) (word : Option Nat) : Prop :=
  ∃ x y i j, checker.hit a left x i = true ∧ checker.hit a right y j = true ∧
    check (prepare x.2) (prepare y.2) word = true

/-- The two hosts may use different resolvers, witnesses and arithmetic.
    The admitted table and ordered key pair are the same. -/
theorem certified_parity {a : Bank} {l r : Nat} {w v : Option Nat}
    (hw : certified a l r w) (hv : certified a l r v) : w = v := by
  obtain ⟨x, y, i, j, hx, hy, first⟩ := hw
  obtain ⟨s, t, m, n, hs, ht, second⟩ := hv
  have ex := Option.some.inj (checker.certified_outcome_unique
    (x := some x) (y := some s) hx hs)
  have ey := Option.some.inj (checker.certified_outcome_unique
    (x := some y) (y := some t) hy ht)
  subst s t
  exact parity _ _ _ _ first second

/-- Reuse needs a fresh comparison to this pair's original certified result.
    Equality of two independently proposed words alone supplies no certificate. -/
theorem reuse_iff {a : Bank} {l r : Nat} {first : Option Nat}
    (h : certified a l r first) (next : Option Nat) :
    next = first ↔ certified a l r next :=
  ⟨fun eq => eq.symm ▸ h, fun ok => certified_parity ok h⟩

end Portable
#print axioms Portable.certified_parity
#print axioms Portable.reuse_iff
