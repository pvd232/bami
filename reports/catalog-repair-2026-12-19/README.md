# VIPER discovery archive repair — 2026-12-19

The active BAMI cloud discovery index contained three terminal advertisements
from the December 14 preparation runs whose `stored_at` fields used the old
flat local snapshot format. The current verifier expects a nested snapshot
reference. The underlying terminal documents also use the old format.

The three original advertisements were copied to
`gs://bami-viper-495543090294/viper/pvd232/bami_fresh_20261214/legacy-discovery/flat-local-v2/`
outside the active discovery namespace, compared byte-for-byte with their
source generations, and removed from the active index using generation
preconditions. The [archive receipt](archive-receipt.json) records both storage
addresses, generations, advertisement hashes and original run-document hashes.

All three terminal-document hashes match their unchanged committed BAMI
records. The underlying snapshots, manifests, artifact payloads and Git
history were preserved. The archived preparation fit remains directly
recoverable using the pinned historical path described in the
[project README](../../README.md); its 4,863,170-byte
`control_programs.npz` payload was retrieved from the cloud blob store
and verified against SHA-256
`04a3cd33a7e4d409ed10d66f0ad3925ede0381767a97bf8a5aea0205673b5acf`.
The current preparation-derived experiments already admit the historical
inputs by their pinned payload identities; see
[the preprocessing experiment](../../scripts/preprocessing.py).

An independent scan validated all 38 active terminal advertisements
at the time of the check, with zero legacy preparation advertisements
remaining. New publications were permitted throughout the repair.

## Full catalog verification

On VIPER revision [75c6f36d](https://github.com/pvd232/viper/commit/75c6f36d26b9da945434e63c99462f71bcd21c0e), a fresh Mac workspace with
an empty catalog ran the unmodified `Catalog.sync()` verifier using
the configured work-account cloud identity. The run accepted all
37 terminal advertisements in its initial listing and rejected zero.
The database SHA-256 was
`47cf0c043b73450441bdd6289d2db9b45106807a9479b7c048dfd88b627a3259`.
Querying the completed catalog returned 37 runs without pagination.
The direct `artifact(resolved_yaml, "control_programs")` lookup for
run `01MA776QAHRVQFDN6PG45V46CC` returned a verified Artifact.
The independent 38-record index check took place during concurrent
publication, after the full sync had begun.

The cloud archive receipt itself has SHA-256
`422003d105d77e7a34ebcdb808e260fa9ff3c65bb261679dfb1e40fa4e1b2c05`.
No verifier behavior was relaxed, no historical payloads were deleted,
and no new cloud workers were allocated for this repair.
