import Std

/-!
# Cell retention

## Purpose

Define the BAMI cell selection policy and derive the fraction of
cells retained and rejected during quality control (QC).

## Selection policy

- Retain control cells that pass QC.
- Reject control cells that fail QC.
- Retain all perturbed cells.

## Mathematical definitions

Let:

- N be the total number of cells.
- K be the number of retained cells.
- R be the number of rejected cells.

We define:

    Retention rate = K / N
    Exclusion rate = R / N

Both rates are undefined when N = 0.

## Proof objectives

1. Retained and rejected cells account for the entire population.

       K + R = N

2. We can recover the rejected count through subtraction.

       R = N - K

3. The executable metric agrees with the mathematical definition.

4. Retention and exclusion sum to one.

       K / N + R / N = 1

## Assumptions

Each cell has an established control classification and QC decision.
The derivation of those decisions belongs to the cell quality metrics.
-/

namespace Bami.Metrics.CellRetention


/-!
## 1. Representing a cell

For this metric, we need only two properties of each cell.

We represent both properties using Boolean values.

    true  = yes
    false = no

A Lean structure is similar to a Python dataclass.
-/

/-- A cell and its quality-control classification. -/
structure Cell where

  -- Is this a non-targeting control cell?
  isControl : Bool

  -- Does this cell satisfy the quality-control thresholds?
  passesQC : Bool


/-!
## 2. Defining the selection policy

Define retention and rejection independently.

This allows us to prove that the two definitions are consistent.
-/

/-- Determine whether a cell should be retained. -/
def keep (cell : Cell) : Bool :=

  -- Controls must satisfy the QC thresholds.
  if cell.isControl then
    cell.passesQC

  -- All perturbed cells are retained.
  else
    true


/-- Determine whether a cell should be rejected. -/
def reject (cell : Cell) : Bool :=

  -- A cell is rejected precisely when it is a control
  -- and fails the quality-control thresholds.
  --
  -- && means logical AND.
  -- ! means logical negation.
  cell.isControl && !cell.passesQC


/-!
## 3. Counting cells

List Cell represents an ordered collection of cells.

Nat represents a natural number:

    0, 1, 2, 3, ...

We use natural numbers because cell counts are whole,
nonnegative quantities.
-/

/-- Count the cells satisfying the retention policy. -/
def kept (cells : List Cell) : Nat :=

  -- First filter the population using our retention rule.
  -- Then count the remaining cells.
  (cells.filter keep).length


/-- Count the cells satisfying the rejection policy. -/
def rejected (cells : List Cell) : Nat :=

  -- Apply the independently defined rejection rule.
  (cells.filter reject).length


/-!
## 4. Proving that the counts add up

Theorem:

    K + R = N

We prove this by induction over the list of cells.

Base case:

    An empty population contains zero retained cells
    and zero rejected cells.

    0 + 0 = 0

Inductive case:

    Suppose the theorem holds for an existing population.

    K + R = N

    Introduce one additional cell.

    If retained:

        (K + 1) + R = N + 1

    If rejected:

        K + (R + 1) = N + 1

    In either case, the equality is preserved.
-/

/-- Retained and rejected cells account for the full population. -/
theorem counts_add_up (cells : List Cell) :

    kept cells + rejected cells = cells.length := by

  -- Expand the definitions of our two counting functions.
  unfold kept rejected

  -- Prove the statement by induction over the list.
  induction cells with

  -- Base case: the empty list.
  --
  -- rfl proves that both sides reduce to the same value.
  | nil => rfl

  -- Inductive case: one cell followed by the remaining population.
  --
  -- cell       = the additional cell
  -- rest       = the remaining population
  -- hypothesis = the theorem already established for rest
  | cons cell rest hypothesis =>

    -- Ask Lean to consider our retention and rejection rules
    -- and establish the equality for the enlarged population.
    grind [keep, reject]


/-!
## 5. Deriving a computational optimization

We have established:

    K + R = N

Rearranging gives:

    R = N - K

This means we can calculate the rejected count without
filtering the population a second time.
-/

/-- Subtraction correctly recovers the number of rejected cells. -/
theorem rejected_by_subtraction (cells : List Cell) :

    cells.length - kept cells = rejected cells := by

  -- Introduce our previously established theorem as a fact.
  --
  -- Lean now knows that:
  --
  --     kept cells + rejected cells = cells.length
  have counts := counts_add_up cells

  -- omega solves linear arithmetic over natural numbers
  -- and integers using the available mathematical facts.
  omega


/-!
## 6. Representing exact fractions

Rat represents a rational number.

For example, Lean can represent 1/3 exactly, preserving both
its numerator and denominator.

This lets us establish mathematical correctness before
introducing floating-point representation and rounding.
-/

/-- Express a population count as a fraction of a positive total. -/
def fraction (part total : Nat) : Rat :=

  -- Convert the numerator to a rational number so that
  -- division preserves fractional values.
  (part : Rat) / total


/-!
## 7. Implementing the retention metric

Our metric returns two quantities:

    (retention rate, exclusion rate)

The type Rat × Rat represents a pair of rational numbers.

Option allows us to explicitly represent undefined results.

    some (r, e) = defined retention and exclusion rates
    none        = undefined rates

We calculate the retained count once and derive the excluded
count using the optimization established in Section 5.
-/

/-- Calculate the exact retention and exclusion rates. -/
def rates (cells : List Cell) : Option (Rat × Rat) :=

  -- N: total number of cells.
  let total := cells.length

  -- K: number of cells retained by the QC policy.
  let keptCount := kept cells

  -- An empty population has undefined rates.
  if total = 0 then
    none

  -- Calculate both fractions using the retained count.
  else
    some (
      fraction keptCount total,
      fraction (total - keptCount) total
    )


/-!
## 8. Proving metric correctness

Our implementation calculates:

    (K / N, (N - K) / N)

Our mathematical specification requires:

    (K / N, R / N)

We must establish that these expressions agree for every
possible population, including an empty population.

The mathematical specification uses the independently
defined rejection predicate.
-/

/-- The optimized metric agrees with direct population counting. -/
theorem rates_correct (cells : List Cell) :

    -- The executable implementation.
    rates cells =

      -- The independently specified mathematical result.
      if cells.length = 0 then
        none
      else
        some (
          fraction (kept cells) cells.length,
          fraction (rejected cells) cells.length
        ) := by

  -- Expand the executable metric.
  --
  -- Then apply our earlier theorem:
  --
  --     N - K = R
  --
  -- simp only restricts simplification to the definitions
  -- and theorems explicitly listed here.
  simp only [rates, rejected_by_subtraction]


/-!
## 9. Proving conservation

For every nonempty population, we expect:

    K / N + R / N = 1

The mathematical derivation is:

    K / N + R / N

    = K × (1 / N) + R × (1 / N)

    = (K + R) × (1 / N)

    = N × (1 / N)

    = 1

We reproduce each of these steps in Lean.
-/

/-- Retention and exclusion sum to one for a nonempty population. -/
theorem rates_add_up

    -- The population under consideration.
    (cells : List Cell)

    -- Our assumption that the population is nonempty.
    (h : cells.length > 0) :

    -- The mathematical statement we want to prove.
    fraction (kept cells) cells.length +
    fraction (rejected cells) cells.length = 1 := by

  -- Step 1.
  --
  -- Establish that the denominator is nonzero.
  --
  -- Our assumption concerns a natural number.
  -- We transfer that fact to its rational representation.
  have nonzero : (cells.length : Rat) ≠ 0 := by
    exact_mod_cast Nat.ne_of_gt h

  -- Step 2.
  --
  -- Expand our fraction helper.
  --
  --     K / N + R / N
  unfold fraction

  -- Step 3.
  --
  -- Rewrite division as multiplication by the reciprocal.
  --
  --     K × (1 / N) + R × (1 / N)
  --
  -- rw means rewrite.
  rw [Rat.div_def, Rat.div_def]

  -- Step 4.
  --
  -- Factor out the common denominator.
  --
  --     (K + R) × (1 / N)
  --
  -- The left arrow applies a theorem in reverse.
  -- natCast_add combines the two natural-number counts
  -- before converting their sum to a rational number.
  rw [← Rat.add_mul, ← Rat.natCast_add]

  -- Step 5.
  --
  -- Apply our population accounting theorem.
  --
  --     K + R = N
  --
  -- This leaves:
  --
  --     N × (1 / N) = 1
  --
  -- mul_inv_cancel establishes this final equality using
  -- our proof that N is nonzero.
  rw [counts_add_up, Rat.mul_inv_cancel _ nonzero]


/-!
## 10. Executable tests

An example is an unnamed theorem.

We use examples to verify concrete inputs and expected outputs.

The decide +kernel tactic asks Lean's kernel to evaluate
a decidable mathematical statement directly.
-/

-- A small population containing three cells.
def sample : List Cell := [

  -- A control that passes QC.
  -- Expected outcome: retained.
  { isControl := true, passesQC := true },

  -- A control that fails QC.
  -- Expected outcome: rejected.
  { isControl := true, passesQC := false },

  -- A perturbed cell that fails the QC thresholds.
  -- Expected outcome: retained under our selection policy.
  { isControl := false, passesQC := false }

]


-- Test 1.
-- A passing control is retained.
example :
    keep { isControl := true, passesQC := true } = true := by
  decide +kernel


-- Test 2.
-- A failing control is rejected.
example :
    reject { isControl := true, passesQC := false } = true := by
  decide +kernel


-- Test 3.
-- A failing perturbed cell is retained.
example :
    keep { isControl := false, passesQC := false } = true := by
  decide +kernel


-- Test 4.
-- A passing perturbed cell is retained.
example :
    keep { isControl := false, passesQC := true } = true := by
  decide +kernel


-- Test 5.
-- Two of our three example cells are retained.
example : kept sample = 2 := by
  decide +kernel


-- Test 6.
-- One of our three example cells is rejected.
example : rejected sample = 1 := by
  decide +kernel


-- Test 7.
-- Verify the exact retention and exclusion fractions.
example : rates sample = some (2/3, 1/3) := by
  decide +kernel


-- Test 8.
-- An empty population has undefined rates.
example : rates [] = none := by
  decide +kernel


-- Test 9.
-- A population containing only passing controls
-- has complete retention.
example :
    rates [
      { isControl := true, passesQC := true }
    ] = some (1, 0) := by
  decide +kernel


-- Test 10.
-- A population containing only failing controls
-- has complete exclusion.
example :
    rates [
      { isControl := true, passesQC := false }
    ] = some (0, 1) := by
  decide +kernel


/-!
## 11. Inspecting the logical foundations

Ask Lean to list every axiom used by our proofs.

This provides a simple audit of the mathematical foundations
supporting each theorem.

We expect only standard Lean axioms.
Any occurrence of sorryAx indicates an incomplete proof.
-/

#print axioms counts_add_up
#print axioms rejected_by_subtraction
#print axioms rates_correct
#print axioms rates_add_up


end Bami.Metrics.CellRetention