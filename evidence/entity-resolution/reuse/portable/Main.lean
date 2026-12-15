import Cosine

/-! Test driver. The input consists of decimal unsigned words, one row per
    line, a blank separator, then one zero-based pair and proposal per line.
    The production boundary still requires authenticated keys and words. -/
open Portable

def readRow (s : String) : Option Vector := do
  let xs ← (s.splitOn " ").mapM String.toNat?
  guard (!xs.isEmpty && xs.all (fun w => w < 2^32 && (w / 2^23) % 256 != 255))
  return prepare xs

def testClaim (rows : Array Vector) (line : String) : Option Bool := do
  let [a,b,word] := line.splitOn " " | none
  let x ← rows[← a.toNat?]?
  let y ← rows[← b.toNat?]?
  guard (x.entries.length == y.entries.length)
  let w ← if word == "-" then pure none else some <$> word.toNat?
  return check x y w

def main : IO Unit := do
  let input ← (← IO.getStdin).readToEnd
  let [matrix,claims] := input.trimAscii.toString.splitOn "\n\n"
    | throw (IO.userError "expected rows and claims")
  let some rows := (matrix.splitOn "\n").mapM readRow
    | throw (IO.userError "invalid binary32 row")
  let some ok := (claims.splitOn "\n").mapM (testClaim rows.toArray)
    | throw (IO.userError "invalid pair")
  IO.println (String.ofList (ok.map fun b => if b then '1' else '0'))
