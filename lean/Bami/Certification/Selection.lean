import Std

namespace Bami.Certification.Selection

/-- A source occurrence. The payload is the exact little-endian row in hex. -/
structure Row where
  restart : Nat
  column : Nat
  label : Nat
  bits : String
  deriving DecidableEq, Repr

/-- Source authentication supplies the producer binding, axis and all rows in file order. -/
structure Source where
  identity : String
  genes : List String
  rows : List Row
  deriving DecidableEq

structure Key where
  a : Nat
  b : Nat
  r : Nat
  s : Nat
  deriving DecidableEq, Repr

abbrev Group := List Row
abbrev Entry := Key × List Group

def roles (k : Key) : List (Nat × Nat) :=
  [(k.r, k.a), (k.r, k.b), (k.s, k.a), (k.s, k.b)]

def matchesRole (q : Nat × Nat) (x : Row) : Prop :=
  x.restart = q.1 ∧ x.label = q.2

instance (q : Nat × Nat) (x : Row) : Decidable (matchesRole q x) := by
  unfold matchesRole
  infer_instance

/-- Independent specification by structural recursion. Every match contributes once. -/
def occurrences (q : Nat × Nat) : List Row → Group
  | [] => []
  | x :: xs => if matchesRole q x then x :: occurrences q xs else occurrences q xs

def eligible (rows : List Row) (k : Key) : Prop :=
  0 < k.r ∧ k.r < k.s ∧ ∀ q ∈ roles k, ∃ x ∈ rows, matchesRole q x

instance (rows : List Row) (k : Key) : Decidable (eligible rows k) := by
  unfold eligible
  infer_instance

def required (rows : List Row) (keys : List Key) : List Entry :=
  (keys.filter (fun k => decide (eligible rows k))).map fun k =>
    (k, (roles k).map fun q => occurrences q rows)

def select (rows : List Row) (k : Key) : Option Entry :=
  let groups := (roles k).map fun q => rows.filter fun x => decide (matchesRole q x)
  if 0 < k.r ∧ k.r < k.s ∧ groups.all (fun g => !g.isEmpty) then some (k, groups)
  else none

theorem ordered (q : Nat × Nat) (rows : List Row) :
    rows.filter (fun x => decide (matchesRole q x)) = occurrences q rows := by
  induction rows with
  | nil => rfl
  | cons x xs ih =>
    by_cases h : matchesRole q x <;> simp [occurrences, h, ih]

theorem present (q : Nat × Nat) (rows : List Row) :
    (!(rows.filter (fun x => decide (matchesRole q x))).isEmpty) = true ↔
      ∃ x ∈ rows, matchesRole q x := by
  simp [List.filter_eq_nil_iff]

theorem select_spec (rows : List Row) (k : Key) :
    select rows k = if eligible rows k then
      some (k, (roles k).map fun q => occurrences q rows) else none := by
  unfold select
  simp only [List.all_eq_true, List.forall_mem_map, present]
  simp only [eligible, ordered]

theorem enumerate_spec (rows : List Row) (keys : List Key) :
    keys.filterMap (select rows) = required rows keys := by
  induction keys with
  | nil => rfl
  | cons k ks ih =>
    unfold required at *
    by_cases h : eligible rows k <;>
      simp [select_spec, h, ih]

/-- All pairs in panel order, then both restart axes in increasing one-based order. -/
def domain (pairs : List (Nat × Nat)) (n : Nat) : List Key :=
  pairs.flatMap fun p => (List.range n).flatMap fun r =>
    (List.range n).map fun s => ⟨p.1, p.2, r+1, s+1⟩

theorem key_domain (pairs : List (Nat × Nat)) (n : Nat) (k : Key) :
    k ∈ domain pairs n ↔ (k.a,k.b) ∈ pairs ∧ 0 < k.r ∧ k.r ≤ n ∧ 0 < k.s ∧ k.s ≤ n := by
  rcases k with ⟨a,b,r,s⟩
  simp only [domain, List.mem_flatMap, List.mem_map, List.mem_range, Key.mk.injEq]
  constructor
  · rintro ⟨p,hp,i,hi,j,hj,ha,hb,hr,hs⟩
    subst a b r s
    exact ⟨by simpa using hp, by omega, by omega, by omega, by omega⟩
  · rintro ⟨hp,hr,hn,hs,hm⟩
    exact ⟨(a,b),hp,r-1,by omega,s-1,by omega,rfl,rfl,by omega,by omega⟩

/-- A malformed decoded submission is none. A group denotes only its raw arithmetic
    mean, with denominator the list length. There is no normalization operation. -/
def check (src : Source) (keys : List Key) (proposal : Option (Source × List Entry)) : Bool :=
  decide (proposal = some (src, keys.filterMap (select src.rows)))

theorem groups_complete (src : Source) (keys : List Key)
    (proposal : Option (Source × List Entry)) :
    check src keys proposal = true ↔
      proposal = some (src, required src.rows keys) := by
  simp [check, enumerate_spec]

theorem unique_domain (pairs : List (Nat × Nat)) (n : Nat) (h : pairs.Nodup) :
    (domain pairs n).Nodup := by
  unfold domain List.Nodup
  apply List.pairwise_flatMap.mpr
  constructor
  · intro p _
    apply List.pairwise_flatMap.mpr
    constructor
    · intro i _
      apply List.pairwise_map.mpr
      exact List.nodup_range.imp (by simp)
    · apply List.nodup_range.imp
      intro i j hij x hx y hy
      obtain ⟨_,_,rfl⟩ := List.mem_map.mp hx
      obtain ⟨_,_,rfl⟩ := List.mem_map.mp hy
      simp [hij]
  · apply h.imp
    intro p q hpq x hx y hy
    obtain ⟨_,_,hx⟩ := List.mem_flatMap.mp hx
    obtain ⟨_,_,hy⟩ := List.mem_flatMap.mp hy
    obtain ⟨_,_,rfl⟩ := List.mem_map.mp hx
    obtain ⟨_,_,rfl⟩ := List.mem_map.mp hy
    intro he
    injection he with ha hb
    exact hpq (Prod.ext ha hb)

theorem unique_keys (src : Source) (pairs : List (Nat × Nat)) (n : Nat) (h : pairs.Nodup) :
    ((required src.rows (domain pairs n)).map Prod.fst).Nodup := by
  simp only [required, List.map_map, Function.comp_def]
  rw [show (fun x : Key => x) = id from rfl, List.map_id]
  exact (unique_domain pairs n h).filter _

theorem rejected (src : Source) (keys : List Key) (p : Option (Source × List Entry)) :
    check src keys p = false ↔ p ≠ some (src, required src.rows keys) := by
  simp [check, enumerate_spec]

private def fixture : Source := ⟨"fit", ["g"],
  [⟨1,0,1,"0"⟩,⟨1,1,1,"0"⟩,⟨1,2,2,"1"⟩,⟨2,0,1,"2"⟩,⟨2,1,2,"3"⟩]⟩

private def k : Key := ⟨1,2,1,2⟩

theorem boundaries :
    select fixture.rows k = some (k, [[⟨1,0,1,"0"⟩,⟨1,1,1,"0"⟩],[⟨1,2,2,"1"⟩],
      [⟨2,0,1,"2"⟩],[⟨2,1,2,"3"⟩]]) ∧
    check fixture [k] (some (fixture, [(k, [[⟨1,0,1,"0"⟩,⟨1,1,1,"0"⟩],[⟨1,2,2,"1"⟩],
      [⟨2,0,1,"2"⟩],[⟨2,1,2,"3"⟩]])])) = true ∧
    select fixture.rows ⟨1,3,1,2⟩ = none ∧
    select fixture.rows ⟨1,2,2,2⟩ = none ∧
    check fixture [k] none = false ∧
    check fixture [k] (some (fixture, [])) = false ∧
    check fixture [k] (some (fixture, [(k, [[⟨1,1,1,"0"⟩,⟨1,0,1,"0"⟩],[⟨1,2,2,"1"⟩],
      [⟨2,0,1,"2"⟩],[⟨2,1,2,"3"⟩]])])) = false := by decide

/-- The panel specializes groups_complete to exactly the archived pair/restart domain. -/
theorem panel_iff (src : Source) (pairs : List (Nat × Nat)) (n : Nat)
    (entries : List Entry) :
    check src (domain pairs n) (some (src, entries)) = true ↔
      entries = required src.rows (domain pairs n) := by
  simp [groups_complete]

theorem eligible_iff (src : Source) (pairs : List (Nat × Nat)) (n : Nat)
    (k : Key) (groups : List Group) :
    (k,groups) ∈ required src.rows (domain pairs n) ↔
      ((k.a,k.b) ∈ pairs ∧ 0 < k.r ∧ k.r ≤ n ∧ 0 < k.s ∧ k.s ≤ n) ∧
      eligible src.rows k ∧ groups = (roles k).map (fun q => occurrences q src.rows) := by
  simp only [required, List.mem_map, List.mem_filter, key_domain, decide_eq_true_eq, Prod.mk.injEq]
  constructor
  · rintro ⟨x,⟨h,e⟩,rfl,rfl⟩
    exact ⟨h,e,rfl⟩
  · rintro ⟨h,e,rfl⟩
    exact ⟨k,⟨h,e⟩,rfl,rfl⟩

/-- The decoder supplies the exact value of one coordinate. Retain the full
    denominator even when distinct positions have equal coordinates. -/
def mean (coordinate : Row → Rat) (rows : Group) : Rat :=
  (rows.map coordinate).sum / (rows.length : Rat)

theorem preserves_mean (src : Source) (keys : List Key) (entries : List Entry)
    (accepted : check src keys (some (src,entries)) = true)
    (k : Key) (groups : List Group) (mem : (k,groups) ∈ entries)
    (coordinate : Row → Rat) :
    groups.map (mean coordinate) =
      (roles k).map (fun q => mean coordinate (occurrences q src.rows)) := by
  obtain rfl : entries = required src.rows keys := by simpa [groups_complete] using accepted
  obtain ⟨key,_,he⟩ := List.mem_map.mp mem
  simp only [Prod.mk.injEq] at he
  obtain ⟨rfl,rfl⟩ := he
  simp [List.map_map, Function.comp_def]

end Bami.Certification.Selection

namespace Bami.Certification.Selection

/-- Exclude both endpoint roles for each one-based omitted restart. -/
def withoutRestart (held : Nat) (keys : List Key) : List Key :=
  keys.filter fun k => k.r != held && k.s != held

theorem withoutRestart_iff (held : Nat) (keys : List Key) (k : Key) :
    k ∈ withoutRestart held keys ↔ k ∈ keys ∧ k.r ≠ held ∧ k.s ≠ held := by
  simp [withoutRestart]

theorem withoutRestart_order (held : Nat) (keys : List Key) :
    (withoutRestart held keys).Sublist keys :=
  List.filter_sublist

end Bami.Certification.Selection

namespace Bami.Certification.Selection

/-- A finite binary32 word in units of the least positive subnormal. -/
def units (w : Nat) : Option Int := do
  guard (w < 2 ^ 32)
  let exp := w / 2 ^ 23 % 256
  guard (exp < 255)
  let frac := w % 2 ^ 23
  let n := if exp = 0 then frac else (2 ^ 23 + frac) <<< (exp - 1)
  return if w < 2 ^ 31 then (n : Int) else -(n : Int)

/-- One common factor of two in the denominator preserves the unrounded gap. -/
def numerators (x y z w : Int) :=
  [2*x, 2*y, 2*z, 2*w, x+y, z+w, x+y-(z+w)]

theorem reversal_iff (x y z w : Int) :
    (numerators x y z w)[6]? = some (x+y-(z+w)) ∧
    (x+y-(z+w) < 0 ↔ x+y < z+w) := by
  exact ⟨rfl, by omega⟩

theorem factor_gap (x y z w : Int) :
    (numerators x y z w)[6]? = some ((x-z)+(y-w)) := by
  change some (x+y-(z+w)) = _
  congr 1
  omega

theorem units_boundary :
    units 1 = some 1 ∧ units (2^31+1) = some (-1) ∧
    units (255*2^23) = none ∧ units (2^32) = none := by decide

end Bami.Certification.Selection
