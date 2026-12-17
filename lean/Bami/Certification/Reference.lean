import Std

namespace Bami.Certification.Reference

set_option exponentiation.threshold 2048

def Aligned {α β : Type} (p : α → β → Prop) : List α → List β → Prop
  | [], [] => True
  | a::as, b::bs => p a b ∧ Aligned p as bs
  | _, _ => False

abbrev Raw := List (List Nat)
structure Input where
  key : List Nat
  members : List (List Nat)
  a : Raw
  b : Raw
  c : Raw
  d : Raw

structure Result where
  key : List Nat
  members : List (List Nat)
  values : List Rat
  words : List Nat
  sign : Int
  shortcut : Nat
  deriving DecidableEq

def units (w : Nat) : Int :=
  let e := w / 2^23 % 256
  let m := w % 2^23 + if e = 0 then 0 else 2^23
  let u : Int := Int.ofNat (m * 2^(e-1))
  if w < 2^31 then u else -u

def validGroup (g : Raw) : Bool :=
  !g.isEmpty && g.all fun row => row.length == 2000 &&
    row.all fun w => w < 2^32 && w / 2^23 % 256 != 255

def wellFormed (i : Input) : Bool :=
  let gs := [i.a,i.b,i.c,i.d]
  gs.all validGroup && i.members.map List.length == gs.map List.length && i.key.length == 4

/-- Independent shape and finite-coordinate domain for each selected group. -/
def admissible (g : Raw) : Prop :=
  g ≠ [] ∧ ∀ row ∈ g, row.length = 2000 ∧
    ∀ w ∈ row, w < 2^32 ∧ w / 2^23 % 256 ≠ 255

theorem validGroup_iff (g : Raw) : validGroup g = true ↔ admissible g := by
  simp [validGroup, admissible, List.all_eq_true]

def domain (i : Input) : Prop :=
  (∀ g ∈ [i.a,i.b,i.c,i.d], admissible g) ∧
  i.members.map List.length = [i.a.length,i.b.length,i.c.length,i.d.length] ∧
  i.key.length = 4

theorem wellFormed_iff (i : Input) : wellFormed i = true ↔ domain i := by
  simp [wellFormed, domain, validGroup_iff, and_assoc]

def total (g : Raw) : List Int :=
  (g.map (List.map units)).foldl (List.zipWith (· + ·)) (List.replicate 2000 0)

def dot (a b : List Int) (m n : Nat) : Rat :=
  Rat.divInt (List.zipWith (· * ·) a b).sum (↑(m*n*2^298 : Nat))

/-- Structural sum of coordinate products, independent of zipWith and List.sum. -/
def products : List Int → List Int → Int
  | x::xs, y::ys => x*y + products xs ys
  | _, _ => 0

theorem products_spec (xs ys : List Int) :
    (List.zipWith (· * ·) xs ys).sum = products xs ys := by
  induction xs generalizing ys with
  | nil => cases ys <;> simp [products]
  | cons x xs ih => cases ys <;> simp [products, ih]

def meanDot (a b : Raw) : Rat :=
  Rat.divInt (products (total a) (total b)) (↑(a.length * b.length * 2^298 : Nat))

def requiredFields (i : Input) : List Rat :=
  let x := meanDot i.a i.c
  let y := meanDot i.b i.d
  let z := meanDot i.a i.d
  let w := meanDot i.b i.c
  [x,y,z,w,(x+y)/2,(z+w)/2,(x+y)/2-(z+w)/2]

def fields (i : Input) : List Rat :=
  let a := total i.a
  let b := total i.b
  let c := total i.c
  let d := total i.d
  let x := dot a c i.a.length i.c.length
  let y := dot b d i.b.length i.d.length
  let z := dot a d i.a.length i.d.length
  let w := dot b c i.b.length i.c.length
  let s := (x+y)/2
  let t := (z+w)/2
  [x,y,z,w,s,t,s-t]

theorem fields_spec (i : Input) : fields i = requiredFields i := by
  simp only [fields, requiredFields, meanDot, dot, products_spec]

-- Neighbour cells in units of 2^-1074. At the largest word the next
-- endpoint is the mathematical 2^1024 overflow boundary's upper neighbour.
def magnitude (m : Nat) : Nat :=
  let e := m / 2^52
  (m % 2^52 + if e = 0 then 0 else 2^52) * 2^(e-1)

def value (w : Nat) : Rat :=
  let x := Rat.divInt (↑(magnitude (w % 2^63))) (2^1074)
  if w < 2^63 then x else -x

def cell (x : Rat) (w : Nat) : Prop :=
  let m := w % 2^63
  let v := x.num.natAbs * 2^1075
  let lo := (magnitude (m-1) + magnitude m) * x.den
  let hi := (magnitude m + magnitude (m+1)) * x.den
  w < 2^64 ∧ m < 2047*2^52 ∧ (w ≥ 2^63 ↔ x < 0) ∧
    (lo < v ∨ (lo = v ∧ m % 2 = 0)) ∧ (v < hi ∨ (v = hi ∧ m % 2 = 0))

instance (x : Rat) (w : Nat) : Decidable (cell x w) := by unfold cell; dsimp; infer_instance

def rounded : List Rat → List Nat → Bool
  | [], [] => true
  | x::xs, w::ws => decide (cell x w) && rounded xs ws
  | _, _ => false

theorem rounding_iff (xs : List Rat) (ws : List Nat) :
    rounded xs ws = true ↔ Aligned cell xs ws := by
  induction xs generalizing ws with
  | nil => cases ws <;> simp [Aligned,rounded]
  | cons x xs ih => cases ws <;> simp [Aligned,rounded,ih]

def classify (x : Rat) : Int := if x > 0 then 1 else if x < 0 then -1 else 0

def conforms (i : Input) (r : Result) : Prop :=
  domain i ∧ r.key = i.key ∧ r.members = i.members ∧
  r.values = requiredFields i ∧ Aligned cell r.values r.words ∧
  r.sign = classify (r.values[6]?.getD 0) ∧
  cell (value (r.words[4]?.getD 0) - value (r.words[5]?.getD 0)) r.shortcut

def checkRow (i : Input) (r : Result) : Bool :=
  wellFormed i && decide (r.key = i.key) && decide (r.members = i.members) &&
  decide (r.values = fields i) && rounded r.values r.words &&
  decide (r.sign = classify (r.values[6]?.getD 0)) &&
  decide (cell (value (r.words[4]?.getD 0) - value (r.words[5]?.getD 0)) r.shortcut)

theorem row_iff (i : Input) (r : Result) : checkRow i r = true ↔ conforms i r := by
  simp only [checkRow,conforms,Bool.and_eq_true,decide_eq_true_eq,rounding_iff,fields_spec,wellFormed_iff,and_assoc]

def inventory (rs : List Result) : Prop :=
  rs.length = 1978 ∧ rs.countP (fun r => r.sign == 1) = 1937 ∧
  rs.countP (fun r => r.sign == -1) = 41 ∧
  rs.countP (fun r => r.words[6]? != some r.shortcut) = 1616 ∧
  (rs.filter (fun r => r.key == [13,15,5,7])).map (fun r => (r.words[6]?,r.shortcut)) =
    [(some 0x3fb705674be9f9ff,0x3fb705674be9fa00)]

instance (rs : List Result) : Decidable (inventory rs) := by unfold inventory; infer_instance

def scan : List Input → List Result → Bool
  | [], [] => true
  | i::is, r::rs => checkRow i r && scan is rs
  | _, _ => false

theorem scan_iff (is : List Input) (rs : List Result) :
    scan is rs = true ↔ Aligned conforms is rs := by
  induction is generalizing rs with
  | nil => cases rs <;> simp [Aligned,scan]
  | cons i is ih => cases rs <;> simp [Aligned,scan,ih,row_iff]

def verify (is : List Input) : Option (List Result) → Bool
  | none => false
  | some rs => decide (inventory rs) && scan is rs

theorem independent_reference (is : List Input) (proposal : Option (List Result)) :
    verify is proposal = true ↔
    ∃ rs, proposal = some rs ∧ inventory rs ∧ Aligned conforms is rs := by
  cases proposal <;> simp [verify,scan_iff]

-- Alignment preserves every occurrence, so uniqueness transfers to the result.
private theorem aligned_keys (is : List Input) (rs : List Result)
    (h : Aligned conforms is rs) : rs.map Result.key = is.map Input.key := by
  induction is generalizing rs with
  | nil => cases rs <;> simp_all [Aligned]
  | cons i is ih =>
    cases rs with
    | nil => simp [Aligned] at h
    | cons r rs =>
      change conforms i r ∧ Aligned conforms is rs at h
      simp only [List.map_cons, h.1.2.1, ih rs h.2]

/-- The fixed oracle and unique source order give complete ordered coverage. -/
theorem panel_reconstructed (is : List Input) (rs : List Result)
    (unique : (is.map Input.key).Nodup) (h : verify is (some rs) = true) :
    inventory rs ∧ Aligned conforms is rs ∧ rs.map Result.key = is.map Input.key ∧
      (rs.map Result.key).Nodup := by
  simp only [verify, Bool.and_eq_true, decide_eq_true_eq, scan_iff] at h
  have keys := aligned_keys is rs h.2
  exact ⟨h.1, h.2, keys, keys.symm ▸ unique⟩

theorem rejected (is : List Input) (proposal : Option (List Result)) :
    verify is proposal = false ↔
    ¬ ∃ rs, proposal = some rs ∧ inventory rs ∧ Aligned conforms is rs := by
  rw [← independent_reference]
  simp

theorem boundaries :
    units 1 = 1 ∧ units 0xbf800000 = -(2^149) ∧ cell 0 0 ∧
    cell (1 + 1/2^53) 0x3ff0000000000000 ∧
    ¬ cell (1 + 1/2^53) 0x3ff0000000000001 ∧
    cell (-1/2^1075) 0x8000000000000000 ∧
    cell (1 + 3/2^53) 0x3ff0000000000002 ∧
    cell (2 - 1/2^53) 0x4000000000000000 ∧
    cell (3/2^1075) 2 ∧ ¬ cell 0 (2^63) ∧
    classify (-1/2^1076) = -1 ∧ classify 0 = 0 ∧ classify 1 = 1 ∧
    rounded [0] [] = false ∧ validGroup [] = false ∧
    verify [] (some []) = false ∧ verify [] none = false := by decide +kernel

end Bami.Certification.Reference
