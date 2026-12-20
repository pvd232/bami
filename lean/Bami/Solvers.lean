import Std

/-!
Exact finite-dimensional solver contracts. Rat represents finite binary inputs
exactly. Floating-point iterates require separate numerical checks.
-/
namespace Bami.Solvers

inductive Group where
  | control | fit | tune | hold | other
  deriving DecidableEq

variable {Cell : Type}

/-- Labels are mutually exclusive. QC controls supply the matching donors. -/
def donor (qc : Cell → Prop) (label : Cell → Group) (i : Cell) : Prop :=
  qc i ∧ label i = .control

def treated (label : Cell → Group) (i : Cell) : Prop :=
  label i = .fit ∨ label i = .tune

def initial (qc : Cell → Prop) (label : Cell → Group) (i : Cell) : Prop :=
  qc i ∧ (label i = .control ∨ treated label i)

def restore (qc : Cell → Prop) (label : Cell → Group) (i : Cell) : Prop :=
  ¬ qc i ∧ treated label i

/-- Over original atlas rows, the second pass restores missing treated cells. -/
theorem coverage (qc : Cell → Prop) (label : Cell → Group) (i : Cell) :
    (initial qc label i ∨ restore qc label i) ↔ donor qc label i ∨ treated label i := by
  unfold initial restore donor
  grind

theorem disjoint (qc : Cell → Prop) (label : Cell → Group) (i : Cell) :
    ¬ (initial qc label i ∧ restore qc label i) := by
  unfold initial restore
  grind

theorem hold_excluded (qc : Cell → Prop) (label : Cell → Group) (i : Cell)
    (held : label i = .hold) : ¬ (initial qc label i ∨ restore qc label i) := by
  rw [coverage]
  simp [donor, treated, held]

variable {I J : Type}

/-- Axes list the features and programs in their stored order. -/
def total (s : List I) (f : I → Rat) : Rat :=
  match s with
  | [] => 0
  | i :: rest => f i + total rest f

private theorem add (s : List I) (f g : I → Rat) :
    total s (fun i => f i + g i) = total s f + total s g := by
  induction s with
  | nil => simp [total, Rat.zero_add]
  | cons a s ih => simp only [total, ih]; grind

private theorem scale (s : List I) (a : Rat) (f : I → Rat) :
    total s (fun i => a * f i) = a * total s f := by
  induction s with
  | nil => simp [total]
  | cons b s ih => simp only [total, ih]; grind

private theorem zero (s : List I) : total s (fun _ => 0) = 0 := by
  induction s <;> simp_all [total, Rat.zero_add]

private theorem swap (s : List I) (t : List J) (f : I → J → Rat) :
    total s (fun i => total t (f i)) = total t (fun j => total s (fun i => f i j)) := by
  induction s with
  | nil => simp [total, zero]
  | cons a s ih =>
    simp only [total, ih]
    rw [add]

private theorem nonneg (s : List I) (f : I → Rat) (h : ∀ i, 0 ≤ f i) :
    0 ≤ total s f := by
  induction s with
  | nil => simp [total]
  | cons a s ih => exact Rat.add_nonneg (h a) ih

/-- D has features in rows and programs in columns. -/
def decode (t : List J) (D : I → J → Rat) (h : J → Rat) (i : I) :=
  total t fun j => D i j * h j

def energy (s : List I) (x : I → Rat) := total s fun i => x i * x i

def loss (s : List I) (t : List J) (D : I → J → Rat) (x : I → Rat)
    (h : J → Rat) := energy s fun i => decode t D h i - x i

/-- Half the derivative of squared reconstruction error. -/
def gradient (s : List I) (t : List J) (D : I → J → Rat) (x : I → Rat)
    (h : J → Rat) (j : J) :=
  total s fun i => (decode t D h i - x i) * D i j

private theorem square (s : List I) (u v : I → Rat) :
    energy s (fun i => u i + v i) =
    energy s u + energy s v + 2 * total s (fun i => u i * v i) := by
  unfold energy
  rw [← scale, ← add, ← add]
  congr 1
  funext i
  grind

private theorem energy_nonneg (s : List I) (x : I → Rat) : 0 ≤ energy s x := by
  apply nonneg s (fun i => x i * x i)
  intro i
  by_cases h : 0 ≤ x i
  · exact Rat.mul_nonneg h h
  · have hn : 0 ≤ -x i := by grind
    have := Rat.mul_nonneg hn hn
    grind

private theorem linear (t : List J) (D : I → J → Rat) (h d : J → Rat) (i : I) :
    decode t D (fun j => h j + d j) i = decode t D h i + decode t D d i := by
  unfold decode
  rw [← add]
  congr 1
  funext j
  grind

private theorem adjoint (s : List I) (t : List J) (D : I → J → Rat)
    (r : I → Rat) (d : J → Rat) :
    total s (fun i => r i * decode t D d i) =
    total t (fun j => d j * total s (fun i => r i * D i j)) := by
  simp only [decode, ← scale]
  rw [swap]
  congr 1
  funext j
  congr 1
  funext i
  grind

theorem expansion (s : List I) (t : List J) (D : I → J → Rat)
    (x : I → Rat) (h d : J → Rat) :
    loss s t D x (fun j => h j + d j) = loss s t D x h +
      energy s (decode t D d) + 2 * total t (fun j => d j * gradient s t D x h j) := by
  unfold loss gradient
  rw [← adjoint s t D (fun i => decode t D h i - x i) d, ← square]
  congr 1
  funext i
  rw [linear]
  grind

/-- A feasible coefficient on the boundary may have positive derivative.
Interior coordinates require zero derivative. -/
def kkt (h g : J → Rat) : Prop :=
  ∀ j, 0 ≤ h j ∧ 0 ≤ g j ∧ h j * g j = 0

/-- The exact NNLS witness minimizes squared error over every feasible row.
No independence of program columns is needed. -/
theorem nnls (s : List I) (t : List J) (D : I → J → Rat)
    (x : I → Rat) (h y : J → Rat) (cert : kkt h (gradient s t D x h))
    (feasible : ∀ j, 0 ≤ y j) : loss s t D x h ≤ loss s t D x y := by
  let d := fun j => y j - h j
  have eq : (fun j => h j + d j) = y := by funext j; unfold d; grind
  have step := expansion s t D x h d
  rw [eq] at step
  have positive : 0 ≤ total t (fun j => d j * gradient s t D x h j) := by
    apply nonneg
    intro j
    obtain ⟨_, hg, hz⟩ := cert j
    have := Rat.mul_nonneg (feasible j) hg
    unfold d
    grind
  have := energy_nonneg s (decode t D d)
  grind

/-- The normal equations give an exact gap for ridge, including unpenalized
least squares at penalty zero. The two energy terms are nonnegative. -/
theorem ridge_gap (s : List I) (t : List J) (D : I → J → Rat)
    (x : I → Rat) (h d : J → Rat) (p : Rat)
    (normal : ∀ j, gradient s t D x h j + p * h j = 0) :
    loss s t D x (fun j => h j + d j) + p * energy t (fun j => h j + d j) =
    loss s t D x h + p * energy t h + energy s (decode t D d) + p * energy t d := by
  have cross : total t (fun j => d j * gradient s t D x h j) =
      -p * total t (fun j => h j * d j) := by
    rw [← scale]
    congr 1
    funext j
    have eq := normal j
    grind
  rw [expansion, square, cross]
  grind

theorem ridge (s : List I) (t : List J) (D : I → J → Rat)
    (x : I → Rat) (h y : J → Rat) (p : Rat) (pos : 0 < p)
    (normal : ∀ j, gradient s t D x h j + p * h j = 0) :
    loss s t D x h + p * energy t h ≤ loss s t D x y + p * energy t y := by
  let d := fun j => y j - h j
  have eq : (fun j => h j + d j) = y := by funext j; unfold d; grind
  have step := ridge_gap s t D x h d p normal
  rw [eq] at step
  have := energy_nonneg s (decode t D d)
  have := Rat.mul_nonneg (Rat.le_of_lt pos) (energy_nonneg t d)
  grind

/-- A right subspace is evaluated by its reconstruction. This statement
is invariant under sign changes or orthogonal rotations within the subspace.
The premise is the isometry property of orthonormal columns. -/
theorem svd_energy (s : List I) (t : List J) (V : I → J → Rat) (x : I → Rat)
    (iso : ∀ z, energy s (decode t V z) = energy t z) :
    let h := fun j => total s fun i => x i * V i j
    loss s t V x h + energy t h = energy s x := by
  intro h
  have cross : total s (fun i => x i * decode t V h i) = energy t h := by
    rw [adjoint]
    rfl
  have identity : loss s t V x h = energy s (fun i => x i + -(decode t V h i)) := by
    unfold loss energy
    congr 1
    funext i
    grind
  have neg : energy s (fun i => -(decode t V h i)) = energy t h := by
    rw [← iso h]
    unfold energy
    congr 1
    funext i
    grind
  have negCross : total s (fun i => x i * -decode t V h i) = (-1) * energy t h := by
    rw [← cross, ← scale]
    congr 1
    funext i
    grind
  rw [identity, square, neg, negCross]
  grind

end Bami.Solvers
