# Private saved-fit selection

This project covers W3-PB-01, BAMI-PM-05 and VR-GROUPS. The [scientific contract](../contracts/portable-metrics.md) supplies the source pins. The [acceptance contract](../contracts/portable-acceptance.md) and [checklist](../checklists/portable-acceptance.md) govern closure.

## Replay

Use the BAMI project environment and the four private handoff inputs outside the checkout. Set `VIPER_SRC` to the integrated VIPER source directory and `VIPER_CHECKER` to its absolute checker path. Supply `VIPER_CHECKER_SHA256` from an independently approved build record. Run from the BAMI root.

```sh
source .venv/bin/activate
command -v python
export PYTHONPATH="$PWD/src:${VIPER_SRC:?}"
export BAMI_PORTABLE_INPUTS="$PWD/../inputs"
export VIPER_CHECKER="${VIPER_CHECKER:?}"
export VIPER_CHECKER_SHA256="${VIPER_CHECKER_SHA256:?}"
(
  set -e
  cd lean
  lean --version
  lake build Bami.Certification.Selection
  lake env leanchecker -v Bami.Certification.Selection
  lake -q lean VerifyAxioms.lean
)
python -m pytest -vv tests/programs/test_portable_selection.py
python scripts/verify_portable_acceptance.py "$BAMI_PORTABLE_INPUTS" \
  --checker "$VIPER_CHECKER" --sha256 "$VIPER_CHECKER_SHA256"
```

Keep the command output private. The CLI reports a local comparison only. It requires a real VIPER checker and prints the source and projection fingerprints. The controller must separately authenticate the accepted VIPER PROJ-01 / VR-MAP receipt for the same integrated revisions, pins, checker and proof builds. A stale, missing or conflicting receipt leaves VR-GROUPS open. The frozen VIPER package digest is `92d1ef118bcf000171cfe0bb065000a833eb64a659d84dccee5f3dade52a1395`. The package digest alone confers no acceptance.

## Source and selection

[Python recovery](../src/bami/diagnostics/portable_selection.py) checks the three file digests, the original attempt and publication bytes, the snapshot's canonical digest and the full two-file inventory against both the source and expected copy. It reads the two metadata members in memory. The archive contains the resolved stage specification's identity, with the specification bytes held separately by the producer.

The pair CSV fixes the 51 ordered pairs. Python buckets all 360 positions by assignment and restart, intersects the two restart sets and takes increasing pairs. The comparison CSV checks every key and count after enumeration. [Tests](../tests/programs/test_portable_selection.py) independently decode the NPY payloads and exhaustively scan the matrix. A flat position is 30 times the zero-based restart plus the zero-based candidate column. CSV keys and Lean row restarts are one-based. The groups for (13, 15, 5, 6) are (133, 146), (127, 147), (167) and (179).

Each group references unmodified little-endian binary32 rows on the original 2,000-gene axis. The arithmetic mean divides by the number of members. The [projection adapter](../src/bami/diagnostics/portable_projection.py) binds the original producer declaration, publication, checker and tensor interpretation. It sends 145 distinct selectors through VIPER, verifies the canonical reply and compares every local member of all 7,912 role bindings with the private table. Equal bytes at separate positions retain both identities.

## Proof and trust boundary

[Selection.lean](Bami/Certification/Selection.lean) defines eligibility by existence in all four roles and specifies occurrences recursively. The executable scans with filters. The theorem `Bami.Certification.Selection.groups_complete` has type

```lean
∀ (src : Source) (keys : List Key) (proposal : Option (Source × List Entry)),
  check src keys proposal = true ↔ proposal = some (src, required src.rows keys)
```

The domain lemmas cover every ordered panel pair and restart combination, with uniqueness for a duplicate-free pair list. The acceptance equality binds source identity, gene order, rows, labels, bits, keys, roles and multiplicities. Malformed submissions decode to none. The mean lemma applies to every rational interpretation of a row coordinate. The witness covers absent programs, distinct equal-valued rows, unequal counts, invalid order and rejection. [VerifyAxioms.lean](VerifyAxioms.lean) checks the target type, theorem origins, module inventory and transitive axioms.

[Replay.lean](Replay.lean) runs the proved decision directly. Python supplies authenticated source rows as hex in flat order and proposed groups as local references. An identical table travels once. A differing submission carries its own table. The reader expands indices before comparison. The executable rejects invalid positions and malformed groups. Process errors and unexpected output fail the replay.

The source boundary includes the original pin authority, SHA-256, metadata and NPZ parsing, row layout, CSV parsing, JSON transport and executable identity. The theorem starts at the decoded source. Independent byte comparisons and runtime tests provide finite evidence for these boundaries. They leave premise approval, independent review, integrated revision binding and retained formal receipts to the controller. Keep private inputs and generated records outside Git. Later certification modules and targets require corresponding audit entries.
