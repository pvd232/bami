# Fixed panel on Apple silicon

VIPER 4f6d2b1cf390fb3f7de9226f5c56ba762ebb51a5, Python 3.14.6, Lean 4.37.0 and the original producer selection. The two fresh processes constructed their own banks, recovered the source expressions, independently priced candidates and compared the selected programs with the canonical expression. The full seven-field route used 145 vectors and 4,639 products. A separate request for only the gap used 472 differences and 1,978 products. The oracle and both processes agreed on all 13,846 exact values and final words, all four memberships per key and all 1,978 signs. The counts were 1,937 positive, 41 negative and zero ties. A separate probe checked all 171 center pairs.

The live run used the initial launcher identified in source.sha256. The packaged launcher preserves this protocol and writes new files exclusively. The retained receipt and outputs are private. The replay tests use the packaged reader on these existing records. From the configured project run `python -m pytest tests/programs/test_portable_comparison.py`. Set BAMI_PORTABLE_INPUTS to the pinned source directory, BAMI_PORTABLE_RECORDS to the retained outputs, BAMI_PORTABLE_RECEIPT to the receipt digest below, CHECKER to verifyPortableOutput and PROBE to the pinned viper-probe. To repeat production in a separate directory, generate reference.jsonl with portable_reference in an isolated interpreter and call portable_comparison.launch(data, directory, checker, probe).

Nine replay and rejection cases passed. Ruff, docstrings, formatting and Pyrefly passed. From lean, build Bami.Certification.Reference, run lake env leanchecker -v Bami.Certification.Reference and lake env lean VerifyAxioms.lean. The panel_reconstructed theorem proves aligned fields, identical key order and uniqueness under the reference verifier and source uniqueness premises. It makes no assertion about process isolation or a second host. Host closure remains provisional pending Linux replay, external translation and independent checker evidence.

| Record | SHA-256 |
|---|---|
| receipt.json | 0d71b8eae0b9cb997ea859af6e20dad8eaa6838e99c645d867f5c31c676ef339 |
| reference.jsonl | 46a659d3e09619824778f191056d1a5687266088ec81c833dd0ec2b2593e46ef |
| measurement.json | 42cd9b8dd67b2df59206aa7e273ef9b1af03383bbe3fa5fc573926a7e23649b1 |
| verification.json | 31d86ad9c2b30a2496e7334c5329ed3e8bd6d36eb453414cbf22925b265bc737 |
