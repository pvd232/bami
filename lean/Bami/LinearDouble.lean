import Bami.Solvers

/-!
# Linear Double on one training gene

Each position of `rows` is an equally weighted training observation. The
functions below use the same positions for scaled expression z and the two
nuisance columns u and v. Apply the results independently to every gene.

All arithmetic is rational. In particular, a stored finite float can enter
as its exact decoded value. The centering theorem concerns exact subtraction
and division. For rounded columns use `intercept_error_decomposition`.
-/

namespace Bami.LinearDouble

open Bami.Solvers (total energy)

variable {Cell : Type}

/-- All results about means require a nonempty training population. -/
def mean (rows : List Cell) (x : Cell → Rat) : Rat :=
  total rows x / (rows.length : Rat)

/-- Scale after subtracting the mean on the same training rows. -/
def standardize (rows : List Cell) (x : Cell → Rat) (scale : Rat) (i : Cell) : Rat :=
  (x i - mean rows x) / scale

/-- A single gene's regression intercept and two slopes. -/
structure Fit where
  intercept : Rat
  mito : Rat
  ieg : Rat

/-- Observed minus fitted expression. Recompute from the supplied coefficients. -/
def residual (z u v : Cell → Rat) (b : Fit) (i : Cell) : Rat :=
  z i - b.intercept - b.mito * u i - b.ieg * v i

/-- Ordinary least squares with a free intercept and two unpenalized slopes. -/
def Optimal (rows : List Cell) (z u v : Cell → Rat) (b : Fit) : Prop :=
  ∀ c : Fit, energy rows (residual z u v b) ≤ energy rows (residual z u v c)

/-- Linear Double retains positive values and doubles negative magnitudes. -/
def channels (r : Rat) : Rat × Rat := (max r 0, 2 * max (-r) 0)

private theorem count_pos {rows : List Cell} (h : rows ≠ []) :
    0 < (rows.length : Rat) :=
  Rat.natCast_pos.mpr (List.length_pos_iff.mpr h)

private theorem count_ne_zero {rows : List Cell} (h : rows ≠ []) :
    (rows.length : Rat) ≠ 0 := by
  have := count_pos h
  grind

private theorem mean_total {rows : List Cell} (h : rows ≠ []) (x : Cell → Rat) :
    mean rows x * (rows.length : Rat) = total rows x :=
  Rat.div_mul_cancel (count_ne_zero h)

private theorem scaled_total (rows : List Cell) (x : Cell → Rat) (a d : Rat) :
    total rows (fun i => (x i - a) / d) =
      (total rows x - (rows.length : Rat) * a) / d := by
  induction rows with
  | nil => simp [total, Rat.div_def, Rat.sub_self]
  | cons i rest ih =>
    simp only [total, ih, List.length_cons, Rat.natCast_add]
    simp only [Rat.div_def]
    grind

/-- Any positive scale works, including a supplied training standard deviation.
Only the exact centering and common training population determine the sum. -/
theorem standardization_centered {rows : List Cell} (h : rows ≠ [])
    (x : Cell → Rat) {scale : Rat} (_positive : 0 < scale) :
    total rows (standardize rows x scale) = 0 := by
  unfold standardize
  rw [scaled_total, Rat.mul_comm, mean_total h]
  simp [Rat.div_def, Rat.sub_self]

/-- Moving the intercept by d subtracts d from every full regression residual. -/
private theorem energy_shift (rows : List Cell) (e : Cell → Rat) (d : Rat) :
    energy rows (fun i => e i - d) =
      energy rows e - 2 * d * total rows e + (rows.length : Rat) * d * d := by
  unfold energy
  induction rows with
  | nil => simp [total, Rat.sub_self, Rat.zero_add]
  | cons i rest ih =>
    simp only [total, ih, List.length_cons, Rat.natCast_add]
    grind

/-- Every minimizer has zero residual sum. Shifting the intercept by the
mean residual would otherwise strictly reduce loss with both slopes fixed.
The proof allows linearly dependent nuisance columns. -/
theorem optimal_intercept {rows : List Cell} (h : rows ≠ [])
    {z u v : Cell → Rat} {b : Fit} (fit : Optimal rows z u v b) :
    total rows (residual z u v b) = 0 := by
  let e := residual z u v b
  let d := mean rows e
  let c := { b with intercept := b.intercept + d }
  have shift : residual z u v c = fun i => e i - d := by
    funext i
    simp only [c, e, residual]
    grind
  have best := fit c
  rw [shift, energy_shift] at best
  change energy rows e ≤ energy rows e - 2 * d * total rows e +
    (rows.length : Rat) * d * d at best
  have hd : d * (rows.length : Rat) = total rows e := mean_total h e
  rw [← hd] at best
  have bound : (rows.length : Rat) * (d * d) ≤ 0 := by grind
  have zero : d = 0 := by
    by_cases hp : 0 < d
    · have := Rat.mul_pos (count_pos h) (Rat.mul_pos hp hp)
      grind
    by_cases hn : 0 < -d
    · have := Rat.mul_pos (count_pos h) (Rat.mul_pos hn hn)
      grind
    grind
  change total rows e = 0
  rw [← hd, zero, Rat.zero_mul]

private theorem residual_total (rows : List Cell) (z u v : Cell → Rat) (b : Fit) :
    total rows (residual z u v b) = total rows z - b.intercept * rows.length -
      b.mito * total rows u - b.ieg * total rows v := by
  induction rows with
  | nil => simp [total, Rat.sub_self]
  | cons i rest ih =>
    simp only [total, ih, List.length_cons, Rat.natCast_add]
    unfold residual
    grind

/-- Exact signed error for ANY supplied fit. The first two terms measure
imperfect centering. The last measures failure of the intercept normal
equation. Use the exact residual of the decoded inputs, never a rounded
matrix product. No optimality or centering assumptions enter this identity. -/
theorem intercept_error_decomposition {rows : List Cell} (h : rows ≠ [])
    (z u v : Cell → Rat) (b : Fit) :
    b.intercept - mean rows z =
      -(b.mito * mean rows u + b.ieg * mean rows v) -
        mean rows (residual z u v b) := by
  have divided : (b.intercept * rows.length) / (rows.length : Rat) = b.intercept :=
    Rat.mul_div_cancel (count_ne_zero h)
  unfold mean
  rw [residual_total]
  simp only [Rat.div_def] at divided ⊢
  grind

/-- Compare the regression to any candidate mean, including the exact decoded
value returned by a floating-point reduction. The final term isolates the
candidate's own signed error against the same rational reference. -/
theorem candidate_gap {rows : List Cell} (h : rows ≠ [])
    (z u v : Cell → Rat) (b : Fit) (candidate : Rat) :
    b.intercept - candidate =
      -(b.mito * mean rows u + b.ieg * mean rows v) -
        mean rows (residual z u v b) - (candidate - mean rows z) := by
  rw [← intercept_error_decomposition h]
  grind

/-- A centered design identifies the intercept even when slopes are nonunique. -/
theorem intercept_mean {rows : List Cell} (h : rows ≠ [])
    {z u v : Cell → Rat} {b : Fit} (fit : Optimal rows z u v b)
    (hu : total rows u = 0) (hv : total rows v = 0) :
    b.intercept = mean rows z := by
  have eq := intercept_error_decomposition h z u v b
  have he := optimal_intercept h fit
  simp only [mean, hu, hv, he, Rat.div_def, Rat.zero_mul, Rat.mul_zero] at eq
  unfold mean
  rw [Rat.div_def]
  grind

/-- Removing the regression preserves both NMF input channels at every row.
Only the intercept is subtracted in Linear Double, unlike full residualization. -/
theorem nuisance_invariance {rows : List Cell} (h : rows ≠ [])
    (z x y : Cell → Rat) {sx sy : Rat} (hx : 0 < sx) (hy : 0 < sy)
    {b : Fit} (fit : Optimal rows z (standardize rows x sx) (standardize rows y sy) b)
    (i : Cell) :
    channels (z i - b.intercept) = channels (z i - mean rows z) := by
  rw [intercept_mean h fit (standardization_centered h x hx)
    (standardization_centered h y hy)]

end Bami.LinearDouble
