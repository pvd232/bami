# Reconstructed workload and worker audit

The candidate patch with SHA-256 `8bded54758cd6445cb1ef67d8165fb915a8d9fc529b03c827afdb9c28c3a4d40` failed 24 documentation checks. The repaired implementation documents those boundaries, retains reference and selection audits together and compiles one Lean executable for use in fresh replay processes. The two interpreters start concurrently.

| Scope | Means | Dot products |
|---|---:|---:|
| All occurrences | 47,472 | 23,736 |
| One comparison | 7,912 | 7,912 |
| One of 57 group-size patterns | 1,781 | 6,456 |
| One authorized panel | 145 | 4,639 |

Each scope expanded to 65,850 original rows, 47,472 mean uses and 7,912 input bindings. The 145 groups comprise 103 singletons and 42 nonsingletons. The workers recorded 42 resident evaluations each. These counts measure the pre-rewrite workload.

Run `python -m pytest -v tests/programs/test_portable_reuse.py` with the private input directory set as in the [reference instructions](../../../lean/Reference.md). All 12 cases passed. Ruff formatting, lint, documentation and Pyrefly passed. From the Lean project run `lake build Bami.Certification.Selection replayCounts`, `lake env leanchecker -v Bami.Certification.Selection Bami.Certification.Reference` and `lake env lean VerifyAxioms.lean`. The Mac replay used Python 3.14.6 and Lean 4.37.0. Private logs and inputs remain outside Git.
