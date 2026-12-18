# Private saved-fit reference

W3-PB-02 implements the [VR-ORACLE checks](../contracts/portable-acceptance.md#bami-ref-01).
Use the four private files from the original handoff together. Keep all generated lines,
logs and input material outside Git. The [selection](README.md) authenticates the
producer, interpretation, axis and ordered membership for the replay.

## Run from the BAMI root

```sh
source .venv/bin/activate
export PYTHONPATH="$PWD/src" BAMI_PORTABLE_INPUTS="$PWD/../inputs"
export LEAN_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1
(
  set -e
  cd lean
  lean --version
  lake build Bami.Certification.Reference
  lake env leanchecker -v Bami.Certification.Reference
  lake -q lean VerifyAxioms.lean
)
python -m pytest -vv tests/programs/test_portable_reference.py
```

To retain the independent proposal, use a fresh private destination with restricted permissions.

```sh
umask 077
python -I -B -S src/bami/diagnostics/portable_reference.py "$BAMI_PORTABLE_INPUTS" > "${PRIVATE_DIR:?}/reference.jsonl"
shasum -a 256 "$PRIVATE_DIR/reference.jsonl"
```

The expected SHA-256 is `46a659d3e09619824778f191056d1a5687266088ec81c833dd0ec2b2593e46ef`.
Each line contains the ordered key, four lists of flat positions, seven names, seven reduced
rational strings, seven 16-digit lowercase binary64 words, exact gap sign and shortcut word.
The digest identifies this serialization. It supplements recomputation and replay.

## Arithmetic and independent checks

[The isolated producer](../src/bami/diagnostics/portable_reference.py) pins all four
input byte streams, including the original metadata archive. It decodes little-endian
NPY data directly and scans all restart pairs. The archived comparison table checks
only keys and counts here. Separate tests compare its historical scores and winners.
The [tests](../tests/programs/test_portable_reference.py) inspect the producer's import
syntax and CPython verbose import trace, inject a foreign evaluator, and compare the
independent source against every installed selection row and group.

For each finite binary32 coordinate, the integer unit is 2⁻¹⁴⁹. Sum each coordinate over
the entire group. Divide the sum of coordinate products by both member counts and
2²⁹⁸. Compute ac, bd, ad, bc in that order, then (ac + bd)/2, (ad + bc)/2 and their
exact difference. Classify before rounding. To encode each magnitude, divide at its
binary64 precision and increment the quotient above halfway or at halfway with an odd
quotient. Carry can change the exponent. Exact zero is positive. Negative underflow
retains the sign. Nonfinite source coordinates and overflow fail.

The shortcut decodes the two rounded scores, subtracts exactly and rounds again.
It differs on 1,616 of 1,978 keys. At (13, 15, 5, 7), the exact gap rounds to
`0x3fb705674be9f9ff`. Substituting `0x3fb705674be9fa00` fails. The 13,846 fields
cover 1,937 positive gaps and 41 negative gaps. A mismatch requires checking the pins,
selection, arithmetic and serialization before relying on any output.

## Formal decision and external evidence

[The adapter](../src/bami/diagnostics/reference_replay.py) obtains a fresh authenticated
selection and checks its fingerprint. It requires canonical record bytes, exact field
order and strict row count. [ReplayReference](ReplayReference.lean) expands each source
index against the supplied 360-row table and sends the decoded proposals to
[Reference.verify](Bami/Certification/Reference.lean). The theorem
`Bami.Certification.Reference.independent_reference` states

```lean
∀ (is : List Input) (proposal : Option (List Result)),
  verify is proposal = true ↔
    ∃ rs, proposal = some rs ∧ inventory rs ∧ Aligned conforms is rs
```

The structural product specification sums paired integer coordinates. Rounding cells
compare exact magnitudes against the two adjacent midpoints, admitting equality only
for even words. The decision checks every value, word, key, membership, sign, shortcut
and inventory condition. The rejection theorem covers the complement, including absent
proposals. Tests exercise a changed coordinate, a wrong non-gap word, the sentinel
shortcut and swapped winners with unchanged totals. A tool failure raises an error.

The theorem starts with decoded groups from authenticated selection. Source and Execution
review must bind the actual files, producer, group expansion, input and output parsers,
order, isolation, loaded code, executable identities and run evidence to the candidate.
The Python differential checks and real panel replay give finite evidence. The controller
owns the combined module audit, premise approvals, independent review and retained receipts.
