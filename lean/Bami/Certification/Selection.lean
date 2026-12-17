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

abbrev Positions := List Nat
structure Call where
  key : List Nat
  a : Positions
  b : Positions
  c : Positions
  d : Positions
  deriving DecidableEq

def bindings (i : Call) := [i.a,i.b,i.c,i.d]
def patternOf (i : Call) := (bindings i).map List.length

-- A dot address retains key, ordered root, term, and both role positions.
abbrev Address := List Nat × Nat × Nat × Nat × Nat
abbrev Edge := Address × Positions × Positions

def original (i : Call) : List Edge :=
  let x := fun f j => ((i.key,f,j,0,2),i.a,i.c)
  let y := fun f j => ((i.key,f,j,1,3),i.b,i.d)
  let z := fun f j => ((i.key,f,j,0,3),i.a,i.d)
  let w := fun f j => ((i.key,f,j,1,2),i.b,i.c)
  [x 0 0,y 1 0,z 2 0,w 3 0,x 4 0,y 4 1,z 5 0,w 5 1,x 6 0,y 6 1,z 6 2,w 6 3]

def uses (es : List Edge) := es.flatMap fun e => [e.2.1,e.2.2]

theorem multiplicity (cs : List Call) :
    (cs.flatMap bindings).length = 4*cs.length ∧
    (cs.flatMap original).length = 12*cs.length ∧
    (uses (cs.flatMap original)).length = 24*cs.length := by
  induction cs with
  | nil => simp [uses]
  | cons i cs ih =>
    unfold uses at *
    simp only [List.flatMap_cons,List.flatMap_append,List.length_append,List.length_cons]
    have hb : (bindings i).length = 4 := rfl
    have ho : (original i).length = 12 := rfl
    have hu : ((original i).flatMap fun e => [e.2.1,e.2.2]).length = 24 := rfl
    omega

inductive Mode where | expanded | perCall | pattern | workload
  deriving DecidableEq

def modes := [Mode.expanded,.perCall,.pattern,.workload]
abbrev Node := List Nat × Positions
abbrev Shared := Address × Node × Node

def intern (m : Mode) (i : Call) (e : Edge) : Shared :=
  let (key,f,j,l,r) := e.1
  let scope := fun role => match m with
    | .expanded => key ++ [f,j,role]
    | .perCall => key
    | .pattern => patternOf i
    | .workload => []
  (e.1,(scope l,e.2.1),(scope r,e.2.2))

def graphOf (cs : List Call) (m : Mode) :=
  cs.flatMap fun i => (original i).map (intern m i)

def expand (g : List Shared) : List Edge :=
  g.map fun p => (p.1,p.2.1.2,p.2.2.2)

theorem expansion (cs : List Call) (m : Mode) :
    expand (graphOf cs m) = cs.flatMap original := by
  simp [expand,graphOf,List.map_flatMap,Function.comp_def,intern]

def sizes (g : List Shared) : Nat × Nat :=
  ((Std.HashSet.ofList (g.flatMap fun p => [p.2.1,p.2.2])).size,
   (Std.HashSet.ofList (g.map Prod.snd)).size)

def expectedSizes := [(47472,23736),(7912,7912),(1781,6456),(145,4639)]

def workloadFacts (cs : List Call) : Prop :=
  let gs := Std.HashSet.ofList (cs.flatMap bindings)
  cs.length = 1978 ∧ (Std.HashSet.ofList (cs.map Call.key)).size = 1978 ∧
  (Std.HashSet.ofList (cs.map patternOf)).size = 57 ∧ gs.size = 145 ∧
  (gs.toList.countP fun g => g.length == 1) = 103 ∧
  (gs.toList.countP fun g => g.length > 1) = 42 ∧
  ((uses (cs.flatMap original)).map List.length).sum = 65850 ∧
  (cs.filter (fun i => i.key == [13,15,2,5])).map (fun i => (i.c,patternOf i)) =
    [([133,146],[2,1,2,2])] ∧
  (cs.filter (fun i => i.key == [13,15,5,6])).map (fun i => (i.a,patternOf i)) =
    [([133,146],[2,2,1,1])]

instance (cs : List Call) : Decidable (workloadFacts cs) := by
  unfold workloadFacts
  dsimp only
  infer_instance

set_option synthInstance.maxSize 2048
abbrev Graphs := List (List Shared)

def acceptGraphs (cs : List Call) : Option Graphs → Bool
  | none => false
  | some gs => decide (workloadFacts cs) && decide (gs = modes.map (graphOf cs)) &&
      decide (gs.map sizes = expectedSizes)

theorem graph_counts (cs : List Call) (proposal : Option Graphs) :
    acceptGraphs cs proposal = true ↔
    workloadFacts cs ∧ proposal = some (modes.map (graphOf cs)) ∧
    (modes.map (graphOf cs)).map sizes = expectedSizes ∧
    (∀ m, expand (graphOf cs m) = cs.flatMap original) ∧
    (cs.flatMap bindings).length = 7912 ∧
    (uses (cs.flatMap original)).length = 47472 ∧
    (cs.flatMap original).length = 23736 ∧ cs.length * 7 = 13846 := by
  cases proposal with
  | none => simp [acceptGraphs]
  | some gs =>
    simp only [acceptGraphs,Bool.and_eq_true,decide_eq_true_eq,Option.some.injEq]
    constructor
    · rintro ⟨⟨h,rfl⟩,hs⟩
      have n : cs.length = 1978 := h.1
      obtain ⟨b,d,u⟩ := multiplicity cs
      exact ⟨h,rfl,hs,expansion cs,by omega,by omega,by omega,by omega⟩
    · rintro ⟨h,rfl,hs,_⟩
      exact ⟨⟨h,rfl⟩,hs⟩

theorem missing_graph : acceptGraphs [] none = false := by rfl

end Bami.Certification.Selection

namespace Bami.Certification.Selection

-- Decoded worker events. External observers must establish origin, order and completeness.
inductive Action where | resident | retry | spill | restore
  deriving DecidableEq

structure Event where
  pid : Nat
  seq : Nat
  group : Positions
  action : Action
  deriving DecidableEq

-- Node identifiers are array offsets. Keep every root boundary and every
-- operand reference, including dangling links and duplicate table entries.
structure IndexedGraph where
  control : String
  calls : List (List Nat × List Positions)
  means : Array Node
  dots : Array (Nat × Nat)
  roots : List (List Nat)

def tableSizes (g : IndexedGraph) := (g.means.size,g.dots.size)

def controlNames := ["expanded","call","pattern","workload"]

def follow (g : IndexedGraph) (id : Nat) : Option (Node × Node) := do
  let (l,r) ← g.dots[id]?
  return (← g.means[l]?, ← g.means[r]?)

-- Equal root arities and exact call bindings determine the addresses.
-- Both operands at each address come exclusively from the submitted tables.
def links (g : IndexedGraph) := g.roots.flatten.map (follow g)

def integrity (cs : List Call) (g : IndexedGraph) : Prop :=
  g.calls = cs.map (fun c => (c.key,bindings c)) ∧
  g.roots.map List.length = cs.flatMap (fun _ => [1,1,1,1,2,2,4]) ∧
  (Std.HashSet.ofList g.means.toList).size = g.means.size ∧
  (Std.HashSet.ofList g.dots.toList).size = g.dots.size ∧
  (Std.HashSet.ofList g.roots.flatten).size = g.dots.size ∧
  (Std.HashSet.ofList (g.dots.toList.flatMap fun d => [d.1,d.2])).size = g.means.size

instance (cs : List Call) (g : IndexedGraph) : Decidable (integrity cs g) := by
  unfold integrity
  infer_instance

def wired (cs : List Call) (gs : List IndexedGraph) : Prop :=
  gs.map IndexedGraph.control = controlNames ∧
  gs.map tableSizes = expectedSizes ∧
  (∀ g ∈ gs, integrity cs g) ∧
  gs.map links = modes.map fun m => (graphOf cs m).map (fun e => some e.2)

instance (cs : List Call) (gs : List IndexedGraph) : Decidable (wired cs gs) := by
  unfold wired
  infer_instance

-- Independent specification. Each source term requires an actual dot entry
-- and two actual mean entries, in order. Missing or surplus terms fail.
def realizes (g : IndexedGraph) : List Nat → List Shared → Prop
  | [], [] => True
  | i::is, e::es =>
    (∃ l r, g.dots[i]? = some (l,r) ∧ g.means[l]? = some e.2.1 ∧
      g.means[r]? = some e.2.2) ∧ realizes g is es
  | _, _ => False

theorem realizes_iff (g : IndexedGraph) (ids : List Nat) (es : List Shared) :
    ids.map (follow g) = es.map (fun e => some e.2) ↔ realizes g ids es := by
  induction ids generalizing es with
  | nil => cases es <;> simp [realizes]
  | cons i ids ih =>
    cases es with
    | nil => simp [realizes]
    | cons e es =>
      simp only [List.map_cons,List.cons.injEq,ih,realizes]
      apply and_congr_left
      intro _
      cases hd : g.dots[i]? with
      | none => simp [follow,hd]
      | some d =>
        obtain ⟨l,r⟩ := d
        have entry : (∃ a b, some (l,r) = some (a,b) ∧ g.means[a]? = some e.2.1 ∧
            g.means[b]? = some e.2.2) ↔
            g.means[l]? = some e.2.1 ∧ g.means[r]? = some e.2.2 := by
          constructor
          · rintro ⟨a,b,h,ha,hb⟩
            cases h
            exact ⟨ha,hb⟩
          · exact fun h => ⟨l,r,rfl,h⟩
        rw [entry]
        cases hl : g.means[l]? <;> cases hr : g.means[r]? <;>
          simp [follow,hd,hl,hr,Prod.ext_iff]

def allPaths (cs : List Call) : List IndexedGraph → List Mode → Prop
  | [], [] => True
  | g::gs, m::ms => realizes g g.roots.flatten (graphOf cs m) ∧ allPaths cs gs ms
  | _, _ => False

theorem paths_iff (cs : List Call) (gs : List IndexedGraph) (ms : List Mode) :
    gs.map links = ms.map (fun m => (graphOf cs m).map (fun e => some e.2)) ↔
    allPaths cs gs ms := by
  induction gs generalizing ms with
  | nil => cases ms <;> simp [allPaths]
  | cons g gs ih =>
    cases ms <;> simp only [List.map_cons,List.map_nil,List.cons.injEq,
      List.cons_ne_nil,allPaths,ih,links,realizes_iff]

def indexed (cs : List Call) (gs : List IndexedGraph) : Prop :=
  gs.map IndexedGraph.control = controlNames ∧
  gs.map tableSizes = expectedSizes ∧
  (∀ g ∈ gs, integrity cs g) ∧ allPaths cs gs modes

theorem wired_iff (cs : List Call) (gs : List IndexedGraph) :
    wired cs gs ↔ indexed cs gs := by
  unfold wired indexed
  rw [paths_iff]

def resolved (cs : List Call) (g : IndexedGraph) : List Shared :=
  ((cs.flatMap original).map Prod.fst).zip ((links g).filterMap id)

theorem resolve_paths (cs : List Call) (g : IndexedGraph) (m : Mode)
    (h : links g = (graphOf cs m).map (fun e => some e.2)) :
    resolved cs g = graphOf cs m := by
  have addr : (cs.flatMap original).map Prod.fst = (graphOf cs m).map Prod.fst := by
    simp [graphOf,List.map_flatMap,Function.comp_def,intern]
  rw [resolved,h,addr]
  generalize graphOf cs m = es
  induction es with
  | nil => rfl
  | cons e es ih => simp only [List.map_cons,List.filterMap_cons, id_eq,
      List.zip_cons_cons]; exact congrArg (List.cons e) ih

structure Worker where
  pid : Nat
  trace : String
  tables : List IndexedGraph
  counts : List (String × Nat × Nat)
  events : List Event
  claimsSpeed : Bool
  reported : List (Nat × Nat × Nat)

def reports (w : Worker) : Prop :=
  w.counts = w.tables.map (fun g => (g.control,tableSizes g))

instance (w : Worker) : Decidable (reports w) := by
  unfold reports
  infer_instance

def needed (cs : List Call) :=
  (Std.HashSet.ofList (cs.flatMap bindings)).toList.filter (fun g => g.length > 1)

-- Replay the state machine per group independently of global interleaving.
inductive State where | unseen | live | spilled
  deriving DecidableEq

def legal : State → List Action → Prop
  | s, [] => s ≠ .unseen
  | .unseen, .resident::xs => legal .live xs
  | .live, .retry::xs => legal .live xs
  | .live, .spill::xs => legal .spilled xs
  | .spilled, .restore::xs => legal .live xs
  | _, _ => False

def runEvents : State → List Action → Bool
  | s, [] => s != .unseen
  | s, x::xs => match x with
    | .resident => s == .unseen && runEvents .live xs
    | .retry => s == .live && runEvents .live xs
    | .spill => s == .live && runEvents .spilled xs
    | .restore => s == .spilled && runEvents .live xs

theorem events_iff (xs : List Action) (s : State) :
    runEvents s xs = true ↔ legal s xs := by
  induction xs generalizing s with
  | nil => cases s <;> simp [runEvents,legal]
  | cons x xs ih => cases s <;> cases x <;> simp [runEvents,legal,ih]

theorem one_resident (xs : List Action) (s : State) (h : legal s xs) :
    xs.count .resident = if s = .unseen then 1 else 0 := by
  induction xs generalizing s with
  | nil => cases s <;> simp_all [legal]
  | cons x xs ih =>
    cases s <;> cases x <;> simp [legal] at h <;>
      first | contradiction | simp [ih _ h]

def actionsFor (es : List Event) (g : Positions) :=
  (es.filter (fun e => e.group == g)).map Event.action

def attributed (cs : List Call) (w : Worker) : Prop :=
  w.pid > 0 ∧ w.trace ≠ "" ∧ w.claimsSpeed = false ∧
  w.reported = modes.map (fun _ => ((cs.flatMap bindings).length,
    (uses (cs.flatMap original)).length, ((uses (cs.flatMap original)).map List.length).sum)) ∧
  w.events.map Event.seq = List.range w.events.length ∧
  (∀ e ∈ w.events, e.pid = w.pid ∧ e.group ∈ needed cs)

instance (cs : List Call) (w : Worker) : Decidable (attributed cs w) := by
  unfold attributed
  infer_instance

def workerOK (cs : List Call) (w : Worker) :=
  decide (wired cs w.tables ∧ reports w) &&
  acceptGraphs cs (some (w.tables.map (resolved cs))) && decide (attributed cs w) &&
  (needed cs).all (fun g => runEvents .unseen (actionsFor w.events g))

def validWorker (cs : List Call) (w : Worker) : Prop :=
  workloadFacts cs ∧ indexed cs w.tables ∧ reports w ∧
  w.tables.map (resolved cs) = modes.map (graphOf cs) ∧
  (w.tables.map (resolved cs)).map sizes = expectedSizes ∧ attributed cs w ∧
  ∀ g ∈ needed cs, legal .unseen (actionsFor w.events g) ∧
    (actionsFor w.events g).count .resident = 1

theorem worker_iff (cs : List Call) (w : Worker) :
    workerOK cs w = true ↔ validWorker cs w := by
  simp only [workerOK,acceptGraphs,Bool.and_eq_true,decide_eq_true_eq,
    List.all_eq_true,events_iff,validWorker,wired_iff]
  constructor
  · rintro ⟨⟨⟨⟨x,y⟩,⟨⟨a,b⟩,c⟩⟩,d⟩,h⟩
    exact ⟨a,x,y,b,c,d,fun g hg => ⟨h g hg,one_resident _ .unseen (h g hg)⟩⟩
  · rintro ⟨a,x,y,b,c,d,h⟩
    exact ⟨⟨⟨⟨x,y⟩,⟨⟨a,b⟩,c⟩⟩,d⟩,fun g hg => (h g hg).1⟩

def both (cs : List Call) : Option (Worker × Worker) → Bool
  | none => false
  | some (a,b) => a.pid != b.pid && a.trace != b.trace && workerOK cs a && workerOK cs b

theorem observations_iff (cs : List Call) (p : Option (Worker × Worker)) :
    both cs p = true ↔ ∃ a b, p = some (a,b) ∧ a.pid ≠ b.pid ∧ a.trace ≠ b.trace ∧
      validWorker cs a ∧ validWorker cs b := by
  cases p with
  | none => simp [both]
  | some p =>
    rcases p with ⟨a,b⟩
    simp [both,worker_iff,and_assoc]

theorem event_witness :
    runEvents .unseen [.resident,.retry,.spill,.restore] = true ∧
    runEvents .unseen [.resident,.resident] = false ∧
    runEvents .unseen [.restore] = false ∧ both [] none = false := by decide +kernel

end Bami.Certification.Selection

namespace Bami.Certification.Selection

def positions (g : Group) : Positions :=
  g.map fun row => (row.restart - 1) * 30 + row.column

def toCall (e : Entry) : Call :=
  let k := e.1
  let gs := e.2.map positions
  ⟨[k.a,k.b,k.r,k.s],gs[0]?.getD [],gs[1]?.getD [],gs[2]?.getD [],gs[3]?.getD []⟩

def panelDecision (rows : List Row) (pairs : List (Nat × Nat))
    (p : Option (Worker × Worker)) : Bool :=
  both (((domain pairs 12).filterMap (select rows)).map toCall) p

def recovered (cs : List Call) (w : Worker) : Prop :=
  w.tables.map tableSizes = [(47472,23736),(7912,7912),(1781,6456),(145,4639)] ∧
  w.counts.map Prod.snd = expectedSizes ∧
  ∀ g ∈ w.tables, expand (resolved cs g) = cs.flatMap original ∧
    ∀ score : List Edge → List Rat, score (expand (resolved cs g)) = score (cs.flatMap original)

theorem recover_worker (cs : List Call) (w : Worker) (h : validWorker cs w) :
    recovered cs w := by
  have ht := h.2.1.2.1
  refine ⟨ht, ?_, ?_⟩
  · rw [show w.counts = _ from h.2.2.1,List.map_map]
    exact ht
  intro g hg
  have mem := List.mem_map_of_mem (f := links) hg
  rw [((wired_iff cs w.tables).mpr h.2.1).2.2.2] at mem
  obtain ⟨m,_,he⟩ := List.mem_map.mp mem
  rw [resolve_paths cs g m he.symm]
  exact ⟨expansion cs m, fun score => congrArg score (expansion cs m)⟩

theorem reject_counts (cs : List Call) (w : Worker)
    (bad : w.counts.map Prod.snd ≠ w.tables.map tableSizes) :
    workerOK cs w = false := by
  apply Bool.eq_false_iff.mpr
  intro ok
  obtain ⟨ht,hc,_⟩ := recover_worker cs w ((worker_iff cs w).mp ok)
  exact bad (hc.trans ht.symm)

-- Split the first consumer of dot zero, retaining every other root.
def splitDot (g : IndexedGraph) (d : Nat × Nat) : IndexedGraph :=
  { g with dots := g.dots.push d, roots := [g.dots.size] :: g.roots.drop 1 }

theorem reject_split (cs : List Call) (w : Worker) (a b c g : IndexedGraph)
    (d : Nat × Nat) (size : g.dots.size = 4639)
    (tables : w.tables = [a,b,c,splitDot g d]) : workerOK cs w = false := by
  apply Bool.eq_false_iff.mpr
  intro ok
  have ht := (recover_worker cs w ((worker_iff cs w).mp ok)).1
  simp [tables,tableSizes,splitDot,size] at ht

theorem reject_worker (rows : List Row) (pairs : List (Nat × Nat)) (a b : Worker)
    (bad : workerOK ((required rows (domain pairs 12)).map toCall) a = false ∨
      workerOK ((required rows (domain pairs 12)).map toCall) b = false) :
    panelDecision rows pairs (some (a,b)) = false := by
  rw [panelDecision,enumerate_spec,both]
  rcases bad with h | h <;> simp [h]

theorem panel_counts (rows : List Row) (pairs : List (Nat × Nat))
    (p : Option (Worker × Worker)) :
    panelDecision rows pairs p = true ↔
    let cs := (required rows (domain pairs 12)).map toCall
    ∃ a b, p = some (a,b) ∧ a.pid ≠ b.pid ∧ a.trace ≠ b.trace ∧
      validWorker cs a ∧ validWorker cs b ∧ recovered cs a ∧ recovered cs b ∧
      (cs.flatMap bindings).length = 7912 ∧
      (uses (cs.flatMap original)).length = 47472 ∧
      (cs.flatMap original).length = 23736 ∧ cs.length * 7 = 13846 := by
  rw [panelDecision, enumerate_spec, observations_iff]
  let cs := (required rows (domain pairs 12)).map toCall
  constructor
  · rintro ⟨a,b,h,x,y,u,v⟩
    have n : cs.length = 1978 := u.1.1
    obtain ⟨hb,hd,hu⟩ := multiplicity cs
    refine ⟨a,b,h,x,y,u,v,recover_worker cs a u,recover_worker cs b v,?_⟩
    change (cs.flatMap bindings).length = 7912 ∧
      (uses (cs.flatMap original)).length = 47472 ∧
      (cs.flatMap original).length = 23736 ∧ cs.length * 7 = 13846
    omega
  · rintro ⟨a,b,h,x,y,u,v,_⟩
    exact ⟨a,b,h,x,y,u,v⟩

end Bami.Certification.Selection
