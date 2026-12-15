import WireProof

/-! A single-use pipe adapter for the design tests. No payload file can
    change between capture and the checker opening it. -/
namespace Probe

/-- Read exactly one four-line frame. The last newline must be followed by EOF. -/
def accept (msg : String) : Except String String := do
  let [nonce,src,req,obs,""] := msg.splitOn "\n" | throw "framing"
  unless nonce.length == 32 && nonce.toList.all (fun c =>
    c.isDigit || ('a' ≤ c && c ≤ 'f')) do throw "nonce"
  Wire.verify false src req obs
  return nonce

/-- Every positive reply belongs to the nonce and the three actual envelopes
    in this request, in ordinary batch mode. -/
theorem bound {msg nonce : String} (h : accept msg = .ok nonce) :
    ∃ src req obs, msg.splitOn "\n" = [nonce,src,req,obs,""] ∧
      Wire.verify false src req obs = .ok () := by
  unfold accept at h
  split at h
  · rename_i r src req obs eq
    by_cases valid : r.length == 32 && r.toList.all (fun c =>
      c.isDigit || ('a' ≤ c && c ≤ 'f'))
    · cases hv : Wire.verify false src req obs with
      | error e => simp [valid, hv] at h; contradiction
      | ok v =>
        cases v
        simp [valid, hv] at h
        have hn : r = nonce := Except.ok.inj h
        exact ⟨src,req,obs,hn ▸ eq,hv⟩
    · simp [valid] at h; contradiction
  · contradiction
end Probe

/-- A fresh child handles one frame and reports only the fixed verdict and nonce. -/
def main : IO UInt32 := do
  let some msg := String.fromUTF8? (← (← IO.getStdin).readBinToEnd) | return 1
  match Probe.accept msg with
  | .error _ => return 1
  | .ok nonce =>
    IO.println s!"ACCEPT {nonce}"
    return 0

#print axioms Probe.bound
