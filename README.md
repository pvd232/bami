# BAMI

## Metric developer preview

BAMI pins [VIPER e916a29d](https://github.com/pvd232/viper/commit/e916a29d376caa25edee35164bfd90d7ce0a8a5d)
in the project dependencies and lockfile. Run `uv sync --locked` from the
BAMI root to install this revision. On macOS, use `brew install aria2` for
the optional aria2 transport. For certified runs, the preview launcher
uses the matching VIPER source checkout and builds both Lean executables.
Keep that checkout in an adjacent `viper` or `viper-numpy` directory, or set
`VIPER_SOURCE` to its path.

```sh
./scripts/dev_preview.sh -m pytest -q tests/programs/test_restart_batch.py
./scripts/dev_preview.sh scripts/restart_report.py results --inputs "$BAMI_PORTABLE_INPUTS" --archive "$ORIGINAL"
./scripts/dev_preview.sh scripts/restart_report.py results --replay
./scripts/dev_preview.sh scripts/restart_report.py results --verify
```

The first test uses constructed rows. Set BAMI_REPORT to a saved report
directory to include the persisted statistics check. The report needs the
original input directory and diagnostics.bin from the pinned restart study.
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


Run `bami-cpu` on your configured launch host. The private
[cloud-dev repository](https://github.com/pvd232/cloud-dev) owns VM creation,
Git setup, the terminal, and the job runner. Use `bami-cpu --branch BRANCH`
to select a different BAMI checkout. Each development VM and its disk expire
after four hours. Push code and publish artifacts before the deadline.

## Project environment

Run `bash scripts/setup/bootstrap.sh` from the root to install BAMI's locked
Python environment and aria2 on a development machine. The CPU launcher runs
it automatically after cloning.

## Run on a CUDA worker

Run `uv run --locked python scripts/run_pipeline.py` from the repository root.
The driver writes progress to stderr, including in redirected job logs, and
prints the resolved run path to stdout after cloud verification. Set
`VIPER_PROGRESS=0` for a quiet run. Both source downloads use the byte counts
and SHA-256 digests verified in the December 14 run.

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
