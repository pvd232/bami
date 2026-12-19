import Bami.Metrics.CandidateDensity

/-! Independently check candidate screening by a lower bound obtained from
the original finite binary32 coordinates. Hardware only proposes neighbors. -/
namespace Bami.Metrics.CandidateDensity
open Bami.Metrics.Cosine

def gap (a b : Nat) : Nat := (a - b) + (b - a)

def coarseTerm (a b : Nat) : Nat :=
  let v := gap a b - 1
  v * v

/-- Floor-quantization loses less than one grid unit in either direction. -/
theorem coarse_gap_sound (a b h : Nat) (hh : 0 < h) :
    (gap (a / h) (b / h) - 1) * h ≤ gap a b := by
  have ha : a / h * h + a % h = a := by
    simpa [Nat.mul_comm] using Nat.div_add_mod a h
  have hb : b / h * h + b % h = b := by
    simpa [Nat.mul_comm] using Nat.div_add_mod b h
  have hma := Nat.mod_lt a hh
  have hmb := Nat.mod_lt b hh
  by_cases hc : a / h ≤ b / h
  · have hm := Nat.mul_le_mul_right h hc
    simp only [gap, Nat.sub_eq_zero_of_le hc, Nat.zero_add, Nat.sub_mul]
    omega
  · have hc' : b / h ≤ a / h := by omega
    have hm := Nat.mul_le_mul_right h hc'
    simp only [gap, Nat.sub_eq_zero_of_le hc', Nat.add_zero, Nat.sub_mul]
    omega

theorem coarse_term_sound (a b h : Nat) (hh : 0 < h) :
    coarseTerm (a / h) (b / h) * (h * h) ≤ gap a b * gap a b := by
  have hg := coarse_gap_sound a b h hh
  have hs := Nat.mul_le_mul hg hg
  simpa [coarseTerm, Nat.mul_assoc, Nat.mul_left_comm, Nat.mul_comm] using hs

def exactSum : List Nat → List Nat → Nat
  | a :: as, b :: bs => gap a b * gap a b + exactSum as bs
  | _, _ => 0

def coarseSum : List Nat → List Nat → Nat
  | a :: as, b :: bs => coarseTerm a b + coarseSum as bs
  | _, _ => 0

-- Tail-recursive accumulation has the same exact result as coarseSum.
def coarseAcc : List Nat → List Nat → Nat → Nat
  | a :: as, b :: bs, acc => coarseAcc as bs (acc + coarseTerm a b)
  | _, _, acc => acc

theorem coarse_acc_sound (x y : List Nat) (acc : Nat) :
    coarseAcc x y acc = acc + coarseSum x y := by
  induction x generalizing y acc with
  | nil => simp [coarseAcc, coarseSum]
  | cons a as ih =>
    cases y with
    | nil => simp [coarseAcc, coarseSum]
    | cons b bs =>
      simp only [coarseAcc, coarseSum, ih, Nat.add_assoc]

def coarseSumFast (x y : List Nat) : Nat := coarseAcc x y 0

theorem gap_symm (a b : Nat) : gap a b = gap b a := by
  simp [gap, Nat.add_comm]

theorem coarse_sum_symm (x y : List Nat) : coarseSum x y = coarseSum y x := by
  induction x generalizing y with
  | nil => cases y <;> rfl
  | cons a as ih =>
    cases y with
    | nil => rfl
    | cons b bs => simp only [coarseSum, coarseTerm, gap_symm a b, ih bs]

theorem coarse_sum_fast_sound (x y : List Nat) :
    coarseSumFast x y = coarseSum x y := by
  simp [coarseSumFast, coarse_acc_sound]

/-- Every omitted candidate receives a deterministic exact lower bound. -/
theorem coarse_sum_sound (x y : List Nat) (h : Nat) (hh : 0 < h) :
    coarseSum (x.map (· / h)) (y.map (· / h)) * (h * h) ≤ exactSum x y := by
  induction x generalizing y with
  | nil => simp [coarseSum, exactSum]
  | cons a as ih =>
    cases y with
    | nil => simp [coarseSum, exactSum]
    | cons b bs =>
      simp only [List.map_cons, coarseSum, exactSum, Nat.add_mul]
      exact Nat.add_le_add (coarse_term_sound a b h hh) (ih bs)

/-- A strict lower bound above the witness radius excludes ties as well. -/
theorem screen_sound (x y : List Nat) (h threshold : Nat) (hh : 0 < h)
    (hex : threshold <
      coarseSum (x.map (· / h)) (y.map (· / h)) * (h * h)) :
    threshold < exactSum x y :=
  Nat.lt_of_lt_of_le hex (coarse_sum_sound x y h hh)

/-- Exact dot product over arbitrary precision natural coordinates. -/
def dotNat : List Nat → List Nat → Nat
  | a :: as, b :: bs => a * b + dotNat as bs
  | _, _ => 0

def squareNorm (x : List Nat) : Nat := dotNat x x

/-- Unboxed unsigned machine-word multiplication and accumulation.
The checked bound ensures this loop never wraps. -/
def dot64Acc : List UInt64 → List UInt64 → UInt64 → UInt64
  | a :: as, b :: bs, acc => dot64Acc as bs (acc + a * b)
  | _, _, acc => acc

theorem dot64_acc_exact (x y : List UInt64) (acc : UInt64)
    (h : acc.toNat + dotNat (x.map UInt64.toNat) (y.map UInt64.toNat) < 2 ^ 64) :
    (dot64Acc x y acc).toNat =
      acc.toNat + dotNat (x.map UInt64.toNat) (y.map UInt64.toNat) := by
  induction x generalizing y acc with
  | nil => simp [dot64Acc, dotNat]
  | cons a as ih =>
    cases y with
    | nil => simp [dot64Acc, dotNat]
    | cons b bs =>
      simp only [List.map_cons, dotNat] at h ⊢
      have hp : a.toNat * b.toNat < 2 ^ 64 := by omega
      have ha : acc.toNat + a.toNat * b.toNat < 2 ^ 64 := by omega
      have hm : (a * b).toNat = a.toNat * b.toNat := by
        rw [UInt64.toNat_mul, Nat.mod_eq_of_lt hp]
      have hs : (acc + a * b).toNat = acc.toNat + a.toNat * b.toNat := by
        rw [UInt64.toNat_add, hm, Nat.mod_eq_of_lt ha]
      have ht : (acc + a * b).toNat +
          dotNat (as.map UInt64.toNat) (bs.map UInt64.toNat) < 2 ^ 64 := by
        rw [hs]
        omega
      simp only [dot64Acc]
      rw [ih bs (acc + a * b) ht, hs]
      omega

theorem dot_bound (x y : List Nat) (cap : Nat)
    (hx : ∀ a ∈ x, a ≤ cap) (hy : ∀ b ∈ y, b ≤ cap) :
    dotNat x y ≤ x.length * (cap * cap) := by
  induction x generalizing y with
  | nil => simp [dotNat]
  | cons a as ih =>
    cases y with
    | nil => simp [dotNat]
    | cons b bs =>
      have ha := hx a (List.mem_cons_self ..)
      have hb := hy b (List.mem_cons_self ..)
      have htail := ih bs
        (fun v hv => hx v (List.mem_cons_of_mem _ hv))
        (fun v hv => hy v (List.mem_cons_of_mem _ hv))
      have hab := Nat.mul_le_mul ha hb
      simp only [dotNat, List.length_cons, Nat.add_mul, Nat.one_mul]
      omega

theorem packed_roundtrip (x : List Nat) (cap : Nat)
    (hx : ∀ a ∈ x, a ≤ cap) (hc : cap < 2 ^ 64) :
    (x.map UInt64.ofNat).map UInt64.toNat = x := by
  induction x with
  | nil => rfl
  | cons a as ih =>
    have ha := Nat.lt_of_le_of_lt (hx a (List.mem_cons_self ..)) hc
    have htail := ih (fun v hv => hx v (List.mem_cons_of_mem _ hv))
    simp only [List.map_cons, UInt64.toNat_ofNat', Nat.mod_eq_of_lt ha, htail]

/-- The actual machine-word dot equals the arbitrary precision dot under
the same cap and length checks used by the screening evaluator. -/
theorem packed_dot_sound (x y : List Nat) (cap : Nat)
    (hx : ∀ a ∈ x, a ≤ cap) (hy : ∀ b ∈ y, b ≤ cap)
    (hc : cap < 2 ^ 64) (hb : x.length * (cap * cap) < 2 ^ 64) :
    (dot64Acc (x.map UInt64.ofNat) (y.map UInt64.ofNat) 0).toNat = dotNat x y := by
  have h := Nat.lt_of_le_of_lt (dot_bound x y cap hx hy) hb
  have hrx := packed_roundtrip x cap hx hc
  have hry := packed_roundtrip y cap hy hc
  have hh : (0 : UInt64).toNat +
    dotNat ((x.map UInt64.ofNat).map UInt64.toNat)
      ((y.map UInt64.ofNat).map UInt64.toNat) < 2 ^ 64 := by
    simpa [hrx, hry] using h
  simpa [hrx, hry] using dot64_acc_exact _ _ 0 hh

/-- The loss from using a coarse grid is bounded by twice the combined
nonnegative L1 mass. This avoids coordinate-level branches in the dot loop. -/
theorem coarse_term_dot_bound (a b : Nat) :
    a * a + b * b ≤ 2 * (a * b) + 2 * (a + b) + coarseTerm a b := by
  by_cases hab : a ≤ b
  · obtain ⟨d, rfl⟩ := Nat.exists_eq_add_of_le hab
    simp only [coarseTerm, gap, Nat.sub_eq_zero_of_le (Nat.le_add_right ..),
      Nat.zero_add, Nat.add_sub_cancel_left, Nat.add_mul, Nat.mul_add]
    cases d with
    | zero => simp <;> omega
    | succ d =>
      simp only [Nat.add_sub_cancel, Nat.add_mul,
        Nat.mul_add, Nat.mul_one, Nat.one_mul]
      have hm := Nat.mul_comm a d
      omega
  · have hba : b ≤ a := by omega
    obtain ⟨d, rfl⟩ := Nat.exists_eq_add_of_le hba
    simp only [coarseTerm, gap, Nat.add_sub_cancel_left,
      Nat.sub_eq_zero_of_le (Nat.le_add_right ..), Nat.add_zero,
      Nat.add_mul, Nat.mul_add]
    cases d with
    | zero => simp <;> omega
    | succ d =>
      simp only [Nat.add_sub_cancel, Nat.add_mul,
        Nat.mul_add, Nat.mul_one, Nat.one_mul]
      have hm := Nat.mul_comm b d
      omega

theorem coarse_dot_inventory_bound (x y : List Nat) (hlen : x.length = y.length) :
    squareNorm x + squareNorm y ≤
      2 * dotNat x y + 2 * (x.sum + y.sum) + coarseSum x y := by
  induction x generalizing y with
  | nil => cases y with
    | nil => simp [squareNorm, dotNat, coarseSum]
    | cons b bs => simp at hlen
  | cons a as ih =>
    cases y with
    | nil => simp at hlen
    | cons b bs =>
      have hl : as.length = bs.length := by simpa using hlen
      have htail := ih bs hl
      have ht := coarse_term_dot_bound a b
      simp only [squareNorm, dotNat, List.sum_cons, coarseSum] at htail ⊢
      omega

def dotLower (x y : List Nat) : Nat :=
  squareNorm x + squareNorm y - (2 * dotNat x y + 2 * (x.sum + y.sum))

/-- Dot-based lower bound is no larger than the existing checked lower bound. -/
theorem dot_lower_sound (x y : List Nat) (hlen : x.length = y.length)
    (h : Nat) (hh : 0 < h) :
    dotLower (x.map (· / h)) (y.map (· / h)) * (h * h) ≤ exactSum x y := by
  have hl : (x.map (· / h)).length = (y.map (· / h)).length := by simpa using hlen
  have hb := coarse_dot_inventory_bound (x.map (· / h)) (y.map (· / h)) hl
  have hm : dotLower (x.map (· / h)) (y.map (· / h)) ≤
      coarseSum (x.map (· / h)) (y.map (· / h)) := by
    unfold dotLower
    omega
  exact Nat.le_trans (Nat.mul_le_mul_right (h * h) hm) (coarse_sum_sound x y h hh)

/-- Use the hardware-proposed L witnesses to set an exact upper radius;
every omitted identity is checked, and uncertain exclusions are recomputed. -/
def analyzeScreened (rows : Array (Array Nat)) (count scale : Nat)
    (hints : Array (List Nat)) (useDot : Bool := true) : Option (Array DensityRow) := do
  let decoded ← prepare rows
  guard (count > 0 ∧ count < decoded.size ∧ scale > 0)
  guard (hints.size = decoded.size)
  let coords := decoded.map fun row => row.toList.map Int.toNat
  let h := 2 ^ 125
  let coarse := coords.map fun row => row.map (· / h)
  let hSquared := h * h
  -- The bound is symmetric: evaluate each unordered pair once.
  let n := coords.size
  let cap := 2 ^ 24
  let bounded := useDot && coarse.all (fun row =>
    row.all (· ≤ cap) && decide (row.length * (cap * cap) < 2 ^ 64))
  let packed := if bounded then coarse.map (List.map UInt64.ofNat) else #[]
  let norms := coarse.map squareNorm
  let masses := coarse.map List.sum
  let mut lower := Array.replicate (n * n) (0 : Nat)
  for i in [:n] do
    let x ← coarse[i]?
    for j in [i+1:n] do
      let y ← coarse[j]?
      let v ← if bounded then do
        let a ← packed[i]?
        let b ← packed[j]?
        let ni ← norms[i]?
        let nj ← norms[j]?
        let li ← masses[i]?
        let lj ← masses[j]?
        let dot := (dot64Acc a b 0).toNat
        pure (ni + nj - (2 * dot + 2 * (li + lj)))
      else pure (coarseSumFast x y)
      lower := lower.set! (i * n + j) v
  let mut result := #[]
  for i in [:coords.size] do
    let x ← coords[i]?
    let hint ← hints[i]?
    guard (hint.length = count ∧ hint.eraseDups.length = count)
    let selected ← hint.mapM fun j => do
      guard (j ≠ i)
      let y ← coords[j]?
      return { index := j, squaredUnits := exactSum x y : Neighbor }
    let sorted := nearest selected count
    let last ← sorted.getLast?
    let mut candidates := selected
    for j in otherIndices coords.size i do
      if !hint.contains j then
        let lo ← lower[(min i j) * n + max i j]?
        if lo * hSquared ≤ last.squaredUnits then
          let y ← coords[j]?
          candidates := { index := j, squaredUnits := exactSum x y } :: candidates
    let neighbors := nearest candidates count
    let bounds ← neighbors.mapM fun n => distanceBounds n.squaredUnits scale
    let density ← mean bounds
    result := result.push ⟨i, neighbors, density⟩
  return result

#guard
  analyzeScreened #[#[1065353216, 0], #[0, 1065353216], #[1065353216, 0]]
    1 8 #[[1], [2], [1]] ==
  analyze #[#[1065353216, 0], #[0, 1065353216], #[1065353216, 0]] 1 8

end Bami.Metrics.CandidateDensity
