import Bami.Annotations

namespace Bami.GeneCatalog

open Bami.Annotations

/-- Association between the experimental intervention label and canonical
    HGNC gene. The first identifies the intervention in the atlas; the
    second identifies its gene in the biological sources. -/
structure Entry where
  perturbationSymbol : String
  hgncId : GeneId
  deriving DecidableEq, Repr

/-- Consumer observations: the intervention-to-gene association,
    expected UniProt accession coverage, and recorded annotation terms. -/
abbrev Observation :=
  Entry × List Accession × List Term

/-- The protein-level source contributes only for an eligible locus. -/
def eligibleAccessions (proteinProducing : Bool)
    (accessions : List Accession) : List Accession :=
  if proteinProducing then accessions else []

/-- Recover the downstream observations from the authenticated source
    context using only the canonical entry. -/
def observe (s : Sources) (entry : Entry) : Observation :=
  (entry,
   eligibleAccessions (s.proteinProducing entry.hgncId) (s.accessions entry.hgncId),
   geneTerms s entry.hgncId)

/-- Proof-only model of the former expanded catalog. The cached attributes
    are the fields that affect its annotation computation. Audit is
    arbitrary additional evidence: source and current Ensembl identifiers,
    approved symbols, resolution routes, and reconciliation status. -/
structure Expanded (Audit : Type) where
  entry : Entry
  cachedProteinProducing : Bool
  cachedAccessions : List Accession
  audit : Audit

/-- The old annotation stage checks these attributes against the same HGNC
    snapshot. Accessions are interpreted in canonical deduplicated order. -/
def Agreement (s : Sources) {Audit : Type} (r : Expanded Audit) : Prop :=
  r.cachedProteinProducing = s.proteinProducing r.entry.hgncId ∧
    r.cachedAccessions = s.accessions r.entry.hgncId

/-- Observations made using the former catalog's copied attributes. -/
def observeExpanded (s : Sources) {Audit : Type} (r : Expanded Audit) : Observation :=
  let accessions := eligibleAccessions r.cachedProteinProducing r.cachedAccessions
  (r.entry, accessions,
   (s.groups r.entry.hgncId).map Term.group ++ accessions.flatMap (proteinTerms s))

/-- Retrieving the attributes from their source preserves every observation
    of the former representation, over records agreeing with that source. -/
theorem projection_preserves (s : Sources) {Audit : Type}
    (r : Expanded Audit) (h : Agreement s r) :
    observeExpanded s r = observe s r.entry := by
  rcases h with ⟨hProtein, hAccessions⟩
  cases hEligible : s.proteinProducing r.entry.hgncId <;>
    simp [observeExpanded, observe, eligibleAccessions, geneTerms,
      hProtein, hAccessions, hEligible]

/-- The admissible former records, relative to a fixed source snapshot. -/
abbrev ValidRow (s : Sources) (Audit : Type) :=
  { r : Expanded Audit // Agreement s r }

/-- Erase the copied HGNC fields and the resolution-only evidence. -/
def reduce {s : Sources} {Audit : Type} (r : ValidRow s Audit) : Entry :=
  r.val.entry

def oldObservation (s : Sources) {Audit : Type} (r : ValidRow s Audit) : Observation :=
  observeExpanded s r.val

/-- VIPER's Sufficient criterion: equal reduced representations give
    equal observations, with the source context held fixed. -/
theorem reduce_sufficient (s : Sources) (Audit : Type) :
    ∀ x y : ValidRow s Audit,
      reduce x = reduce y → oldObservation s x = oldObservation s y := by
  intro x y h
  calc
    oldObservation s x = observe s (reduce x) :=
      projection_preserves s x.val x.property
    _ = observe s (reduce y) := congrArg (observe s) h
    _ = oldObservation s y :=
      (projection_preserves s y.val y.property).symm

/-- VIPER's Minimal criterion: equivalence in both directions between
    equality of observations and equality of the reduced representation. -/
theorem reduce_minimal (s : Sources) (Audit : Type) :
    (∀ x y : ValidRow s Audit,
      reduce x = reduce y → oldObservation s x = oldObservation s y) ∧
    (∀ x y : ValidRow s Audit,
      oldObservation s x = oldObservation s y → reduce x = reduce y) := by
  constructor
  · exact reduce_sufficient s Audit
  · intro x y h
    exact congrArg Prod.fst h

/-- Reduction preserves the observations of a complete ordered catalog,
    including accession coverage and all gene membership sets. -/
theorem catalog_preserves (s : Sources) (Audit : Type)
    (rows : List (ValidRow s Audit)) :
    rows.map (oldObservation s) = (rows.map reduce).map (observe s) := by
  induction rows with
  | nil => rfl
  | cons r rs ih =>
    have head : oldObservation s r = observe s (reduce r) :=
      projection_preserves s r.val r.property
    simp only [List.map_cons]
    rw [head, ih]

end Bami.GeneCatalog
