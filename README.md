# BAMI

## Metric developer preview

BAMI uses the editable VIPER checkout at `../viper`. The
`tool.vp` section in `pyproject.toml` selects the VIPER commit for
new workers. Run `uv sync --locked` after both checkouts are present.
On macOS, use `brew install aria2` for the optional aria2 transport.
The preview launcher builds the Lean executables with Lake.

```sh
./scripts/dev_preview.sh -m pytest -q tests/programs/test_restart_batch.py
./scripts/dev_preview.sh scripts/restart_report.py results --inputs "$BAMI_PORTABLE_INPUTS" --archive "$ORIGINAL"
./scripts/dev_preview.sh scripts/restart_report.py results --replay
./scripts/dev_preview.sh scripts/restart_report.py results --verify
```

The first test uses constructed rows. Set BAMI_REPORT to a saved report
directory to include the persisted statistics check. On a provisioned worker, `BAMI_PORTABLE_INPUTS` points to `inputs/` and
`ORIGINAL` points to `inputs/diagnostics.bin`.
Use a fresh output directory for each new run. The first report command saves
the registry and receipt. Run `--replay` to write or replace the four outputs.
Run `--verify` to check `report.json`, `report.html`, `reference.jsonl` and
`measurement.records.jsonl` byte for byte against the authenticated replay.
It leaves the files untouched and names any missing or changed output.

### Certified cell retention

The [QC stage](src/bami/data/qc.py) evaluates
[cell retention](src/bami/diagnostics/cell_retention.py) against the
[Lean definition](lean/Bami/Metrics/CellRetention.lean). The stage supplies
the control mask and the result of the QC thresholds separately. It checks
the exact retention fraction against the number of rows written to the
selection. The proof covers the retention policy given these masks. The QC
thresholds and the input data remain experimental choices.

The locked VIPER wheel includes the checker. Use Lean 4.37 with Lake to
compile project proofs. From the BAMI root, activate the environment and
exercise both the Boolean and rational specifications on synthetic data.

```sh
source .venv/bin/activate
python scripts/replay_metric_documents.py create /tmp/bami-report
```

Copy the entire new directory, including its hidden `.viper` store, to a
second host with the same BAMI revision. From that checkout, run

```sh
source .venv/bin/activate
python scripts/replay_metric_documents.py verify /tmp/bami-report
```

The reader reconstructs both reports from the saved evidence. A different
checker records its own verification alongside the original. For external
review, obtain the intended result references independently of the report.
The bundled `results.json` serves as the index for this demonstration.

After changing a Lean declaration, run `python scripts/export_metrics.py`
and review the generated [bindings](src/bami/proofs.py) before committing.

### Write with verified data

Once a QC run finishes, export its measurement once from the BAMI root.
Use the run ID printed by VIPER or pass a specific measurement digest
with `--result` in place of `--run`.

```sh
source .venv/bin/activate
python scripts/paper_metrics.py --run "$QC_RUN_ID"
```

The [exporter](scripts/paper_metrics.py) calls `publication.verify_result` on
the selected measurement. It writes exact ratios, percentages rounded to two
decimal places and the original result digest into `paper/latex/metrics.tex`.
From the LaTeX directory, load the definitions once in the preamble.

```tex
\input{metrics}
```

Use the macros in your own prose, tables or graphics. For example, the following
line belongs after the document begins.

```tex
We retained \CellRetentionPercent\% of cells ($\CellRetentionRatio$).
```

Edit and typeset normally. Before submission, run
`python scripts/paper_metrics.py --run "$QC_RUN_ID" --check` from the BAMI
root. This replays the source measurement and compares the generated file.
Author-written captions, plots, formatting and the final PDF remain under
author control. The example reports use synthetic inputs.

### Development VM

Run `vp cpu bami` with the updated launcher to provision both
repositories. The launcher installs the Lean toolchain selected by
`lean/lean-toolchain`, builds the listed Lake targets and restores the VIPER
cache from the configured bucket. Allow roughly 24 GB for the unique payloads.
The five pinned files under `inputs/` include the original restart archive.
Use `--branch BRANCH` to select a different BAMI branch.

## Project environment

Run `bash scripts/setup/bootstrap.sh` from the BAMI root to install
the locked Python environment and aria2 on a development machine.

## Run on a CUDA worker

Run `uv run --locked python scripts/run_pipeline.py` from the repository root.
[The driver](scripts/run_pipeline.py) verifies four runs and prints their IDs
and resolved paths. One VIPER workflow shares verified inputs and publishes
in the background. The driver reports the current publication state and
operation path before exiting. A successful exit allows pending uploads.
Before retiring the worker, run `viper save` and confirm it reports
`complete`. Set `VIPER_PROGRESS=0` for
quiet logs. [The pipeline](src/bami/pipeline.py) declares the following work.

1. Retrieve the original K562 atlas from Figshare. Estimate the three 5-MAD
   bounds from all non-targeting controls once. Keep every perturbed cell and
   the controls that pass. [CellQC](src/bami/data/qc.py) supplies the original
   row indices and cell IDs to both normalization and control preparation.
   Normalize retained cells to 10,000 counts per cell followed by log1p.
2. Split the retained controls by cell ID with seed 9 into approximately 80%
   training, 10% development and 10% confirmation. Rank the 2,000 panel genes
   using raw counts from training controls alone. All three partitions use
   that panel and the original full-library totals. Development and confirmation
   cells contribute to global QC bounds before the split.
3. Independently, [the gene stages](src/bami/data/annotation_stages.py) read
   intervention labels and identifiers from the original atlas observations.
   The HGNC and UniProt files come from VIPER run `01MA7B7XBEHP8S2B1DKWGAYTMB`.
   The 2,057 catalog entries determine the order of the 6,766-column matrix
   and the TxPert split vector (1,703 FIT, 82 TUNE, 272 HOLD). Both resources
   are published alongside the cell artifacts for later use.
4. Run NB10 Full, Linear Double and Poisson Clip as separate CUDA variants.
   Each reads only the shared training artifact. Linear Double centers each
   scaled gene on its training mean, rounded once to binary32. Each fit supplies
   360 candidates to [consensus clustering](src/bami/data/control_consensus.py).
   Apply the same strict density cutoff of 0.7214 to every representation.
   Lean checks all ten K-means starts together before selecting the minimum inertia.
   Keep primary clusters represented in at least nine distinct restarts.
   The rows of `programs` in each `consensus.npz` follow `retained_cluster_ids`.

Provision the `candidateDensity` and `exactKMeans` targets listed in
`pyproject.toml` before fitting. The matrix stage builds its own Lean checker.
[Solver verification](scripts/solvers/README.md) is independent of this pipeline.

## Storage

The current [storage settings](viper.toml) publish `viper://pvd232/bami_fresh_20261214`
under the `viper` prefix in
`gs://bami-viper-495543090294`. Compute and storage belong to
`jep-casanare-03`. Commit the version pointers after verified publication.
Each pointer refers to the exact copy and object generations in its bucket.

## Control program results

[December 14 run and reproducible audit](reports/control-programs-2026-12-14/README.md)
covers the reconstruction baseline, restart stability and limits of the fit.

## Pipeline performance

[December 14 pipeline benchmark](reports/pipeline-2026-12-14/README.md)
compares storage layouts on the same L4 and records per-stage CPU, GPU,
disk and network measurements through verified cloud publication.

## Verified center comparison

The [saved-fit diagnostic](scripts/verify_center_cosine.py) compares retained
centers 13 and 15 by default. Use `--all-pairs` to compare all 171 distinct
pairs among the 19 retained centers in original row order. Each cosine uses
the shared gene order and fitted weights. The separate `mean_cosine` column
measures stability across restarts.

The lockfile pins [VIPER 0.7.6b5](https://github.com/pvd232/viper/commit/530f34701ec74f22410120ba92fb415d94f57782)
and its source archive digest. Keep this version and the same checker for
execution and reload. Install Lake with the Lean 4.28.0 toolchain. The
[build command](src/bami/diagnostics/checker.py) checks the archive before
building and the executable before installation. It supports Linux x86-64
and macOS arm64. Run the build once per environment.

Set `BAMI_SAVED_RUN` to the recovered directory for run
`01M9T4BSFRVMK5YZMV0935DDT6`, with its original `gpu` records and
`stages` payload. Run from the BAMI source root.

```bash
uv sync --locked
export PYTHONPATH="$PWD/src"
uv run --locked python -m bami.diagnostics.checker
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
uv run --locked python -m pytest -q tests/programs
uv run --locked python scripts/verify_center_cosine.py \
    "$BAMI_SAVED_RUN" "$HOME/verified-diagnostics" \
    --policy checked_cosine --all-pairs
```

The command prints the saved `reference.json` and `diagnostic.svg` paths.
Open the SVG in a browser to inspect each measured pair. BAMI renders the
verified record after reload, without rescoring. Use `--repetitions N` to
repeat the entire selection and preserve every occurrence. Keep the frozen
plan and reference in trusted storage separate from the measurement payload.

`checked_cosine` uses an integer proposal and a Lean checker. Both workers
must produce the nearest binary64 value to the exact cosine of the source
binary32 coordinates, with ties to even. A zero norm gives an undefined
result. VIPER checks the certificate before writing and on independent
reload. The same input words and ordered keys therefore give one accepted
score across hosts. A warm session can reuse this decision while both
workers keep reporting the verified words for the same plan.

The default `bitwise` policy compares the two local NumPy results exactly.
BLAS reductions can differ across machines. `absolute` requires agreement
within 10⁻¹². `attribution` makes a provenance claim only. Every policy
requires aligned inputs, correct original rows and valid execution evidence.

The [integration tests](tests/programs/test_bound_cosine.py) independently
compare all 171 pairs against local NumPy or the portable word digest, reject
substitutions and check full lookup coverage separately from the saved pair.

The [saved comparison matrix](reports/verified-centers-2026-12-15/README.md)
shows all 171 scores from the earlier 0.7.6b4 bitwise run.
