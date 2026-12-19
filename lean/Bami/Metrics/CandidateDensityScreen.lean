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

/-- Use the hardware-proposed L witnesses to set an exact upper radius;
every omitted identity is checked, and uncertain exclusions are recomputed. -/
def analyzeScreened (rows : Array (Array Nat)) (count scale : Nat)
    (hints : Array (List Nat)) : Option (Array DensityRow) := do
  let decoded ← prepare rows
  guard (count > 0 ∧ count < decoded.size ∧ scale > 0)
  guard (hints.size = decoded.size)
  let coords := decoded.map fun row => row.toList.map Int.toNat
  let h := 2 ^ 125
  let coarse := coords.map fun row => row.map (· / h)
  let hSquared := h * h
  -- The bound is symmetric: evaluate each unordered pair once.
  let n := coords.size
  let mut lower := Array.replicate (n * n) (0 : Nat)
  for i in [:n] do
    let x ← coarse[i]?
    for j in [i+1:n] do
      let y ← coarse[j]?
      let v := coarseSumFast x y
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
