import Std

namespace Bami.Annotations

/-- HGNC identifies genes; UniProt identifies protein entries. The same
    string cannot silently substitute for an identifier in another domain. -/
structure GeneId where
  value : String
  deriving DecidableEq, Repr

structure Accession where
  value : String
  deriving DecidableEq, Repr

/-- Each constructor owns a separate identifier namespace. GO identifiers
    have one identity across the three GO aspects; the source label and
    aspect are column metadata whose consistency is checked during parsing. -/
inductive Term where
  | group (id : Nat)
  | go (id : String)
  | keyword (label : String)
  deriving DecidableEq, Repr

/-- Decoded membership evidence from the pinned HGNC and UniProt files.
    A list records source assignments, rather than biological ground truth.
    HGNC supplies both groups and accessions; UniProt supplies GO and keywords.
    Validation of the original bytes and the identity join precedes this model. -/
structure Sources where
  proteinProducing : GeneId → Bool
  groups : GeneId → List Nat
  accessions : GeneId → List Accession
  go : Accession → List String
  keywords : Accession → List String

/-- Independently specify the relation the matrix must encode. Gene groups
    require direct HGNC evidence; protein terms require an eligible gene,
    an HGNC-linked accession, and that accession's UniProt assignment. -/
def Recorded (s : Sources) (g : GeneId) : Term → Prop
  | .group id => id ∈ s.groups g
  | .go id =>
      s.proteinProducing g = true ∧
        ∃ p ∈ s.accessions g, id ∈ s.go p
  | .keyword label =>
      s.proteinProducing g = true ∧
        ∃ p ∈ s.accessions g, label ∈ s.keywords p

/-- Enumerate one protein's attributes, keeping its namespaces distinct. -/
def proteinTerms (s : Sources) (p : Accession) : List Term :=
  (s.go p).map Term.go ++ (s.keywords p).map Term.keyword

/-- Collect gene-group memberships and, for protein-producing genes,
    project all linked protein annotations onto the gene. Repeated witnesses
    are harmless: membership of a list is a proposition, rather than a count. -/
def geneTerms (s : Sources) (g : GeneId) : List Term :=
  (s.groups g).map Term.group ++
    if s.proteinProducing g then
      (s.accessions g).flatMap (proteinTerms s)
    else []

/-- Soundness and completeness of the join against its relational definition. -/
theorem geneTerms_spec (s : Sources) (g : GeneId) (t : Term) :
    t ∈ geneTerms s g ↔ Recorded s g t := by
  cases t <;> cases h : s.proteinProducing g <;>
    simp [geneTerms, Recorded, proteinTerms, h, List.mem_flatMap, List.mem_map]

/-- Remove repeated term identities while retaining one representative.
    Ordering is incidental here; the persisted vocabulary is sorted separately. -/
def distinct : List Term → List Term
  | [] => []
  | t :: ts =>
      let tail := distinct ts
      if t ∈ tail then tail else t :: tail

theorem distinct_mem (ts : List Term) (a : Term) :
    a ∈ distinct ts ↔ a ∈ ts := by
  induction ts generalizing a with
  | nil => simp [distinct]
  | cons t ts ih =>
    by_cases h : t ∈ distinct ts
    · have ht : t ∈ ts := (ih t).mp h
      simp only [distinct, ite_eq_left h, ih a, List.mem_cons]
      constructor
      · exact Or.inr
      · rintro (rfl | ha)
        · exact ht
        · exact ha
    · simp [distinct, h, ih a]

theorem distinct_nodup (ts : List Term) : (distinct ts).Nodup := by
  induction ts with
  | nil => simp [distinct]
  | cons t ts ih =>
    by_cases h : t ∈ distinct ts <;> simp [distinct, h, ih]

/-- The unfiltered vocabulary is the union over all catalog genes.
    List order here is incidental: Python sorts the distinct terms by family
    and identifier before persisting the column axis. -/
def vocabulary (s : Sources) (genes : List GeneId) : List Term :=
  distinct (genes.flatMap (geneTerms s))

/-- Every recorded term has a column; every column has a recorded witness. -/
theorem vocabulary_spec (s : Sources) (genes : List GeneId) (t : Term) :
    t ∈ vocabulary s genes ↔ ∃ g ∈ genes, Recorded s g t := by
  simp [vocabulary, distinct_mem, List.mem_flatMap, geneTerms_spec]

/-- Every term has exactly one column identity in the reference vocabulary. -/
theorem vocabulary_nodup (s : Sources) (genes : List GeneId) :
    (vocabulary s genes).Nodup := by
  exact distinct_nodup _

/-- The matrix coordinate is defined for ordered gene and column axes. -/
def cell (s : Sources) (genes : List GeneId) (columns : List Term)
    (i : Fin genes.length) (j : Fin columns.length) : Bool :=
  (geneTerms s (genes.get i)).contains (columns.get j)

/-- A true coordinate has source evidence, and source evidence produces true. -/
theorem cell_spec (s : Sources) (genes : List GeneId) (columns : List Term)
    (i : Fin genes.length) (j : Fin columns.length) :
    cell s genes columns i j = true ↔
      Recorded s (genes.get i) (columns.get j) := by
  simp [cell, geneTerms_spec]

/-- A zero states absence of recorded evidence within the supplied source
    relation. This theorem makes no claim about biological ground truth. -/
theorem cell_false_spec (s : Sources) (genes : List GeneId) (columns : List Term)
    (i : Fin genes.length) (j : Fin columns.length) :
    cell s genes columns i j = false ↔
      ¬ Recorded s (genes.get i) (columns.get j) := by
  have correct := cell_spec s genes columns i j
  cases h : cell s genes columns i j <;> simp_all

/-- Protein-ineligible genes can retain direct HGNC group membership. -/
theorem group_independent_of_protein (s : Sources) (g : GeneId) (id : Nat) :
    Recorded s g (.group id) ↔ id ∈ s.groups g := Iff.rfl

/-- A protein-ineligible locus receives no GO or keyword membership through
    the protein projection, even if its HGNC record lists an accession. -/
theorem ineligible_go (s : Sources) (g : GeneId) (id : String)
    (h : s.proteinProducing g = false) : ¬ Recorded s g (.go id) := by
  simp [Recorded, h]

theorem ineligible_keyword (s : Sources) (g : GeneId) (label : String)
    (h : s.proteinProducing g = false) : ¬ Recorded s g (.keyword label) := by
  simp [Recorded, h]

/-- Every Boolean matrix satisfying the same relation on identical axes
    equals the reference matrix pointwise. -/
theorem matrix_unique (s : Sources) (genes : List GeneId) (columns : List Term)
    (other : Fin genes.length → Fin columns.length → Bool)
    (h : ∀ i j, other i j = true ↔ Recorded s (genes.get i) (columns.get j)) :
    other = cell s genes columns := by
  funext i j
  have same := (h i j).trans (cell_spec s genes columns i j).symm
  cases h₁ : other i j <;> cases h₂ : cell s genes columns i j <;> simp_all

end Bami.Annotations
