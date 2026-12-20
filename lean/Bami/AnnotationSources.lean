import Lean
import Bami.GeneCatalog

namespace Bami.AnnotationSources

open Lean Bami.Annotations Bami.GeneCatalog

/-- Source description of a term. A GO identity has exactly one aspect
    and one label in this snapshot. -/
structure Column where
  term : Annotations.Term
  family : String
  label : String
  deriving DecidableEq, Repr

def Column.identifier (c : Column) : String :=
  match c.term with
  | .group id => s!"HGNC_GROUP:{id}"
  | .go id => id
  | .keyword label => "KW:" ++ label

def require (condition : Bool) (message : String) : Except String Unit :=
  if condition then pure () else throw message

def field (j : Json) (name : String) : Except String String :=
  j.getObjValAs? String name

def optionalArray (j : Json) (name : String) : Except String (Array Json) :=
  match j.getObjVal? name with
  | .ok value => value.getArr?
  | .error _ => pure #[]

def digits (value : String) : Bool :=
  !value.isEmpty && value.toList.all (fun c => '0' ≤ c && c ≤ '9')

def geneId (value : String) : Except String GeneId := do
  require (value.startsWith "HGNC:" && digits (value.drop 5).toString) s!"Invalid HGNC ID: {value}"
  pure ⟨value⟩

/-- Parse the canonical map directly from its serialized JSON. -/
def parseCatalog (j : Json) : Except String (Array Entry) := do
  let mut entries := #[]
  let mut ids : Std.HashSet String := {}
  let mut previous := ""
  for row in ← j.getArr? do
    let obj ← row.getObj?
    require (obj.size == 2) "Unexpected catalog fields"
    let symbol ← field row "perturbation_symbol"
    let id ← geneId (← field row "hgnc_id")
    require (!symbol.isEmpty && previous < symbol && !ids.contains id.value)
      "Invalid catalog order or duplicate identity"
    ids := ids.insert id.value
    previous := symbol
    entries := entries.push ⟨symbol, id⟩
  require (!entries.isEmpty) "Empty gene catalog"
  pure entries

/-- HGNC attributes selected by canonical ID; protein links and direct
    gene-group memberships are kept distinct. -/
structure Gene where
  eligible : Bool
  accessions : List Accession
  groups : List Column
  deriving Inhabited

def parseGene (j : Json) : Except String Gene := do
  let eligible := (← field j "locus_type") == "gene with protein product"
  let accessions ← (← optionalArray j "uniprot_ids").mapM fun x => do
    let accession ← x.getStr?
    require (!accession.isEmpty && accession.trimAscii.toString == accession) "Invalid accession"
    pure (Accession.mk accession)
  let ids ← (← optionalArray j "gene_group_id").mapM Json.getNat?
  let names ← (← optionalArray j "gene_group").mapM Json.getStr?
  require (ids.size == names.size) "Unpaired HGNC group arrays"
  let mut groups := []
  for (id, label) in ids.toList.zip names.toList do
    require (id > 0 && !label.trimAscii.isEmpty) "Invalid group"
    groups := ⟨Term.group id, "hgnc_group", label⟩ :: groups
  pure ⟨eligible, accessions.toList, groups.reverse⟩

/-- Scan the original HGNC document for selected IDs. Every selected ID
    must correspond to one approved source record. -/
def parseHgnc (j : Json) (catalog : Array Entry) :
    Except String (Std.HashMap String Gene) := do
  let docs ← (← (← j.getObjVal? "response").getObjVal? "docs").getArr?
  let wanted : Std.HashSet String := catalog.foldl (fun s x => s.insert x.hgncId.value) {}
  let mut seen : Std.HashSet String := {}
  let mut genes : Std.HashMap String Gene := {}
  for row in docs do
    let id ← field row "hgnc_id"
    require (!seen.contains id) s!"Duplicate HGNC ID: {id}"
    seen := seen.insert id
    if wanted.contains id then
      require ((← field row "status") == "Approved") "Unapproved HGNC record"
      genes := genes.insert id (← parseGene row)
  require (genes.size == catalog.size) "Missing catalog HGNC record"
  pure genes

def header : String :=
  "Entry\tGene Ontology (molecular function)\tGene Ontology (biological process)\tGene Ontology (cellular component)\tKeywords\tPfam\tInterPro"

/-- Parse the snapshot's GO field grammar: label followed by a GO accession.
    Semicolon separation and trimmed labels are part of the input grammar. -/
def parseGo (family value : String) : Except String (List Column) := do
  let mut terms := []
  for raw in value.splitOn ";" do
    let item := raw.trimAscii.toString
    if !item.isEmpty then
      match item.splitOn "[GO:" with
      | [name, suffix] =>
        let label := name.trimAscii.toString
        let number := (suffix.dropEnd 1).toString
        require (!label.isEmpty && suffix.endsWith "]" && number.length == 7 && digits number)
          s!"Invalid GO term: {item}"
        let id := "GO:" ++ number
        terms := ⟨Term.go id, family, label⟩ :: terms
      | _ => throw s!"Invalid GO term: {item}"
  pure terms.reverse

/-- Exact TSV grammar of the pinned data: seven unquoted fields per line.
    Empty annotation fields are valid. Pfam and InterPro have no membership
    semantics in the agreed prior. -/
def parseChunk (content : String) (proteins : Std.HashMap String (List Column)) :
    Except String (Std.HashMap String (List Column)) := do
  require (!content.contains '\r' && !content.contains '"') "Unsupported TSV quoting or CR"
  let lines := content.splitOn "\n"
  let first :: rest := lines | throw "Empty TSV"
  require (first == header) "Unexpected UniProt header"
  let rows := if rest.getLast? == some "" then rest.dropLast else rest
  let mut result := proteins
  for line in rows do
    match line.splitOn "\t" with
    | [accession, mf, bp, cc, keywords, _, _] =>
      require (!accession.isEmpty && accession.trimAscii.toString == accession &&
        !result.contains accession) s!"Invalid or repeated accession: {accession}"
      let mut terms := (← parseGo "go_mf" mf) ++ (← parseGo "go_bp" bp) ++
        (← parseGo "go_cc" cc)
      for raw in keywords.splitOn ";" do
        let keyword := raw.trimAscii.toString
        if !keyword.isEmpty then
          terms := ⟨Term.keyword keyword, "keyword", keyword⟩ :: terms
      result := result.insert accession terms
    | _ => throw "Invalid UniProt row width"
  pure result

/-- Decode the biological relation from independent source records. -/
def sources (genes : Std.HashMap String Gene)
    (proteins : Std.HashMap String (List Column)) : Sources where
  proteinProducing g := (genes.getD g.value default).eligible
  groups g := (genes.getD g.value default).groups.filterMap fun c =>
    match c.term with | .group n => some n | _ => none
  accessions g := (genes.getD g.value default).accessions
  go p := (proteins.getD p.value []).filterMap fun c =>
    match c.term with | .go id => some id | _ => none
  keywords p := (proteins.getD p.value []).filterMap fun c =>
    match c.term with | .keyword label => some label | _ => none

def rank (family : String) : Nat :=
  if family == "hgnc_group" then 0 else if family == "go_mf" then 1 else
  if family == "go_bp" then 2 else if family == "go_cc" then 3 else 4

/-- Independently construct column metadata from all selected source
    witnesses. Coverage includes eligible proteins with empty terms. -/
def expectedColumns (catalog : Array Entry) (genes : Std.HashMap String Gene)
    (proteins : Std.HashMap String (List Column)) : Except String (Array Column) := do
  let mut expected : Std.HashSet String := {}
  let mut columns : Std.HashMap String Column := {}
  for entry in catalog do
    let gene := genes.getD entry.hgncId.value default
    let mut witnessed := gene.groups
    if gene.eligible then
      for p in gene.accessions do
        expected := expected.insert p.value
        let some terms := proteins[p.value]? | throw s!"Missing accession {p.value}"
        witnessed := terms ++ witnessed
    for column in witnessed do
      if let some previous := columns[column.identifier]? then
        require (previous == column) s!"Conflicting column {column.identifier}"
      else
        columns := columns.insert column.identifier column
  require (expected.size == proteins.size) "Extra UniProt accessions"
  pure ((columns.toArray.map Prod.snd).qsort (fun a b =>
    rank a.family < rank b.family ||
      (rank a.family == rank b.family && a.identifier < b.identifier)))

end Bami.AnnotationSources
