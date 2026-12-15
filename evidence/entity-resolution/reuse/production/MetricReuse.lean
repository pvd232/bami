import Portable
import Diagnostic

/- A fixed input includes the admitted source, plan and ordered arguments.
   An outcome includes every numerical detail covered by the claim. -/
namespace MetricReuse
variable {I O : Type}

/-- A cheap comparison to the first accepted outcome is an exact replacement
    iff it covers all valid alternatives and preserves acceptance. -/
theorem comparison_iff (accept : I → O → Prop) (compare : O → O → Prop) :
    (∀ i first, accept i first → ∀ next, compare next first ↔ accept i next) ↔
    (∀ i first next, accept i first → accept i next → compare next first) ∧
    (∀ i first next, accept i first → compare next first → accept i next) := by
  constructor
  · intro h
    exact ⟨fun i f n hf hn => (h i f hf n).mpr hn,
           fun i f n hf eq => (h i f hf n).mp eq⟩
  · rintro ⟨complete, sound⟩ i f hf n
    exact ⟨sound i f n hf, complete i f n hf⟩

/-- Exact comparison can replace the numerical checker precisely when each
    frozen input has at most one accepted outcome. Existence is separate. -/
theorem equality_iff (accept : I → O → Prop) :
    (∀ i first, accept i first → ∀ next, next = first ↔ accept i next) ↔
    (∀ i first next, accept i first → accept i next → next = first) := by
  rw [comparison_iff accept Eq]
  exact ⟨And.left, fun h => ⟨h, fun _ _ _ hf eq => eq.symm ▸ hf⟩⟩

example (a : Profiles.ControlFit.Bank) :
    ∀ p : Nat × Nat, ∀ first, Portable.certified a p.1 p.2 first →
      ∀ next, next = first ↔ Portable.certified a p.1 p.2 next :=
  (equality_iff (fun p : Nat × Nat => Portable.certified a p.1 p.2)).mpr
    (fun _ _ _ hf hn => Portable.certified_parity hn hf)

/-- Even with one fixed reference, a tolerance admits distinct outcomes.
    Compare zero with the smallest positive binary64 subnormal. -/
theorem absolute_counterexample :
    ¬ (∀ first, Diagnostic.Valid .absolute false (some 0) first →
         ∀ next, next = first ↔ Diagnostic.Valid .absolute false (some 0) next) := by
  intro h
  have eq := (h (some 0) (by decide) (some 1)).mpr (by decide)
  contradiction

end MetricReuse
#print axioms MetricReuse.comparison_iff
#print axioms MetricReuse.equality_iff
#print axioms MetricReuse.absolute_counterexample
