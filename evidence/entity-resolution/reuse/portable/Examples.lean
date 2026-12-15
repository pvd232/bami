import Nearest
import BoundCosine

/-! Regression checks at exact midpoint and endpoint boundaries. -/
open Portable
set_option exponentiation.threshold 2200

example : units32 1 = 1 ∧ units32 0x80000001 = -1 := by decide
example : units32 0x80000000 = 0 := by decide
example : units64 (2^52 - 1) + 1 = units64 (2^52) := by decide
example : units64 (2^53 - 1) + 1 = units64 (2^53) := by decide

-- 1/2 of the smallest binary64 increment rounds to positive zero.
example : verdict 1 (2^2150) (some 0) = true := by decide
example : verdict 1 (2^2150) (some 1) = false := by decide
-- 3/2 increments selects the next even code in either sign.
example : verdict 3 (2^2150) (some 1) = false := by decide
example : verdict 3 (2^2150) (some 2) = true := by decide
example : verdict (-3) (2^2150) (some (2^63+2)) = true := by decide
example : verdict 0 1 (some (2^63)) = false := by decide
example : verdict 0 0 none = true := by decide
example : verdict 0 0 (some 0) = false := by decide

-- The last midpoint before one rounds up to the even endpoint.
example : verdict (2^54-1) (2^108) (some oneCode) = true := by decide
example : verdict (2^54-1) (2^108) (some (oneCode-1)) = false := by decide
example : verdict 1 1 (some (oneCode+1)) = false := by decide
