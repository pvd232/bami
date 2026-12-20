import Bami.AnnotationSources
import Bami.AnnotationCheck

open Lean Bami.Annotations Bami.AnnotationSources Bami.AnnotationCheck

/-- Candidate axes are decoded from its NPZ by the isolated transport reader. -/
structure Axes where
  hgnc_ids : Array String
  annotation_ids : Array String
  annotation_labels : Array String
  annotation_families : Array String
  deriving FromJson

def parseFile (path : String) : IO Json := do
  match Json.parse (← IO.FS.readFile path) with
  | .ok j => pure j
  | .error e => throw (IO.userError e)

def checked {α : Type} (value : Except String α) : IO α :=
  match value with
  | .ok x => pure x
  | .error e => throw (IO.userError e)

/-- Check the actual Boolean payload with bounds established by shape
    validation. The offset identifies the candidate's row-major coordinate. -/
def validatePayload (s : Sources) (genes : Array GeneId) (columns : Array Bami.Annotations.Term)
    (payload : ByteArray) : Bool :=
  if h : payload.size = genes.size * columns.size then
    payload.data.all (· ≤ 1) &&
    checkRows s genes columns (fun i j =>
      payload.get (i.val * columns.size + j.val) (by
        have hi := i.isLt
        have hj := j.isLt
        rw [h]
        calc
          i.val * columns.size + j.val < i.val * columns.size + columns.size :=
            Nat.add_lt_add_left hj _
          _ = (i.val + 1) * columns.size := by rw [Nat.add_mul, Nat.one_mul]
          _ ≤ genes.size * columns.size := Nat.mul_le_mul_right _ hi) == 1)
  else false

/-- CLI files: canonical catalog, HGNC, decoded axes, raw Boolean bytes,
    then the pinned UniProt chunks. Any invalid source or candidate rejects. -/
def main (args : List String) : IO UInt32 := do
  let catalogPath :: hgncPath :: axesPath :: matrixPath :: chunks := args |
    throw (IO.userError "Expected catalog, HGNC, axes, matrix, and TSV paths")
  let catalog ← checked (parseCatalog (← parseFile catalogPath))
  let genes ← checked (parseHgnc (← parseFile hgncPath) catalog)
  let mut proteins : Std.HashMap String (List Column) := {}
  for path in chunks do
    proteins ← checked (parseChunk (← IO.FS.readFile path) proteins)
  let columns ← checked (expectedColumns catalog genes proteins)
  let axes : Axes ← checked (fromJson? (← parseFile axesPath))
  let rowIds := catalog.map fun row => row.hgncId
  if axes.hgnc_ids != rowIds.map GeneId.value ||
      axes.annotation_ids != columns.map Column.identifier ||
      axes.annotation_labels != columns.map Column.label ||
      axes.annotation_families != columns.map Column.family then
    throw (IO.userError "Candidate axes disagree with source-derived axes")
  let payload ← IO.FS.readBinFile matrixPath
  if !validatePayload (sources genes proteins) rowIds (columns.map Column.term) payload then
    throw (IO.userError "Candidate memberships or Boolean payload disagree with sources")
  IO.println "BAMI_ANNOTATIONS_VERIFIED"
  pure 0
