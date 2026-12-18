# Restart separation under the reduced VIPER ontology

**All 13,846 binary64 fields matched.** Across 1,978 comparisons the original pairing won 1,937 times. A swap won 41 times (2.0728%). There were zero ties. The mean gap was 0.1407955254696955.

The CPU run starts with the saved control fit, its 360 candidates and the 2,000 original coordinates. It covers selection, scoring, independent Lean evaluation, aggregation, publication, report rendering and authenticated replay. The upstream fit stays fixed.

## Evidence

- [receipt.json](https://github.com/pvd232/bami/blob/0572f45c76d34c33f56eb2c2466f635b869253cd/reports/minimal-ontology-2026-12-17/receipt.json) identifies this execution, its verification, diagnostic and report. [parity.json](parity.json) identifies the baseline and the ordered comparison after checking the correspondence of owners.
- [restart-report.zip](https://storage.cloud.google.com/bami-viper-495543090294/ontology/reports/baef1108b319781784dbf6263c5b749dec77262893db520933d1052744f76efd/restart-report.zip) contains the registry, receipt, numerical streams, HTML view and supporting JSON. Its SHA-256 is `f34eb83d13a985c5a743f85520666b9ce4de1de5569274a2d4f495b8736a788d`.
- The [generated wheel](https://storage.cloud.google.com/bami-viper-495543090294/ontology/viper/2ac36ca14dff8dcdb9acead5146fe91313fd5a5e/c0ca42d3cd81307accd1e314cf47ca184aa667aa4176546bf71c9b33b0053147/viper_provenance-0.7.6b5-py3-none-any.whl) came from [VIPER 2ac36ca1](https://github.com/pvd232/viper/commit/2ac36ca14dff8dcdb9acead5146fe91313fd5a5e). Its SHA-256 is `c0ca42d3cd81307accd1e314cf47ca184aa667aa4176546bf71c9b33b0053147`. The linked wheel and the source installation agree on the syntax trees of all Python modules and on all other package bytes.
- The [pre-reduction study](../restart-ontology-2026-12-17/README.md) gives the saved inputs, original report, archive hashes and field-by-field comparison to the historical NumPy CSV.

| Check | Observed result |
| --- | --- |
| Exact rational scoring, seven fields per comparison | Zero mismatches against Lean and the archived packed run |
| Ordered keys, fields, signs and stable ranks | 1,978 of 1,978 matched |
| Group membership and statistics | Overall, 51 pairs and 12 restart omissions matched |
| Report views | All four matched after checking the 41 reversal links |
| Execution independence | 1,978 metric owners and four enclosing owners all fresh |
| Download and restore | Archive matched byte for byte. The registry and receipt alone regenerated all four output files byte for byte |

The historical NumPy CSV is a separate baseline. Its floating-point accumulation differs at 12,407 positions, with maximum absolute difference 3.89 × 10⁻¹⁵. All signs agree. Exact parity here uses the archived packed experiment and independent Lean reference.

## Final source pin

The locked environment uses [VIPER 1f2c2437](https://github.com/pvd232/viper/commit/1f2c24370bb22638416f2e6b2f55bba3aa9743be), which adds the converse Lean inventory check. Building again with `python tools/generate_library.py --dist dist` produced the same bytes for every one of the 154 wheel members, including distribution metadata. The [mapping](https://github.com/pvd232/viper/blob/1f2c24370bb22638416f2e6b2f55bba3aa9743be/docs/reference/ontology-reduction.csv) covers every source and the [proof](https://github.com/pvd232/viper/blob/1f2c24370bb22638416f2e6b2f55bba3aa9743be/lean/Ontology/Reduction.lean) checks the entire emitted inventory.

A second CPU execution from the locked source pin has its own [source-receipt.json](https://github.com/pvd232/bami/blob/0572f45c76d34c33f56eb2c2466f635b869253cd/reports/minimal-ontology-2026-12-17/source-receipt.json) and [source-parity.json](source-parity.json). Both runs gave the same observable report SHA-256, `58a27ac7c68ef54a214ff458f4fd4cf0f374d5d85febf45b2218b8fce2202f03`. The cloud registry belongs to the first run. Use its original [receipt.json](https://github.com/pvd232/bami/blob/0572f45c76d34c33f56eb2c2466f635b869253cd/reports/minimal-ontology-2026-12-17/receipt.json) when restoring it.

## What the comparison preserves

[The comparator](../../src/bami/diagnostics/restart_parity.py) authenticates the original JSON by its pinned digest. It replays the candidate registry, checks every reversal against its key and original row, and requires distinct metric owners. It pairs corresponding owners by original position and preserves each field selector. It then compares the complete ordered report, including every exact fraction, binary64 value and group. Both numerical files also have to match the original bytes directly. The [negative tests](../../tests/programs/test_restart_parity.py) substitute equal-valued rows and alter selected fields.

| File | SHA-256 |
| --- | --- |
| `reference.jsonl` | `46a659d3e09619824778f191056d1a5687266088ec81c833dd0ec2b2593e46ef` |
| `measurement.records.jsonl` | `31f50f8532d72f2368e58f8eb6e6d7045067d87ba211cdbe9ac192b22964c970` |
| `report.json` | `127f7889f8786e65a4e808f8199796b85cb3a6914fc1bf0640574746bf3226cb` |
| `report.html` | `446bbb86e5156240eae47cce654ce36e8d218088a479c4165fb04f5b48c870dd` |

## Reproduce

Use the locked BAMI environment. Extract the original archive into `results/baseline` and the new one into `results/current`. The [restart inputs](https://storage.cloud.google.com/bami-viper-495543090294/ontology/inputs/b13bebadbd0151ab0fd6c5b6a31a2d50addb9a8a4c2706315d194f757cbc7b02/restart-inputs.zip) contain `inputs/` and `diagnostics.bin`. Extract them into `results/source` for a new computation.

```sh
python scripts/restart_report.py results/current --replay
python scripts/check_restart_parity.py results/baseline results/current

(cd lean && lake build restartScores && lake env lean VerifyAxioms.lean)
python scripts/restart_report.py results/fresh --inputs results/source/inputs --archive results/source/diagnostics.bin
python scripts/restart_report.py results/fresh --replay
python scripts/check_restart_parity.py results/baseline results/fresh
```

With the saved fit, pinned fit probe, portable checker, inputs and report available, `python -m pytest -q --tb=short` passed all 95 tests on both the generated wheel and the final source pin. The wheel run emitted a joblib warning about logical core detection.

## Completed field-only audit

The [locked VIPER revision](https://github.com/pvd232/viper/commit/dcd983aec99d1c6cc334f2ac9158593a69294d05) reproduced all 13,846 binary64 fields from the saved fit. The [receipt](lifecycle-receipt.json) records the independent Lean result, the archived packed comparison and the separate historical NumPy differences. The [parity record](lifecycle-parity.json) gives the exact digests.

The installed package produced both numerical streams byte for byte. Authenticated replay checked 1,978 measurements and 41 reversal links. The candidate had 1,982 distinct owners, all fresh against the frozen baseline, the Linux control and a separate source run. After mapping fresh identities to their checked positions with [observations](../../src/bami/diagnostics/restart_parity.py), the entire report matched the Linux control and source run, including all 64 groups and four views.

## Wider library audit

The [checkpoint receipts](library-parity.json) record the installed VIPER source, locked archive hash, full execution receipt and report digests for each subsequent reduction. Each CPU run starts from the same saved fit, replays its own registry and compares both streams to the original bytes. Each checkpoint also checks that all 1,982 owners are fresh relative to the preceding audit runs.

The final checkpoint uses the registry directly through
`Records.transaction`. The final installation also reopens two previously
published graphs in read mode. The `prior_graph_replay` digests identify
the original audit report (`finalreport`) and the report immediately before
the catalog change (`report3`). Both match the prior canonical bytes with
all original owner identities intact.
