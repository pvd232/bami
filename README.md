# BAMI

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

Use the [matching VIPER checkout](https://github.com/pvd232/viper/tree/6aa235d5233ca412954fe9981bf318d900234c68)
alongside the locked BAMI environment. The wheel in the lockfile predates
the packed diagnostic worker. Keep the same VIPER version and checker
for execution and reload. Set
`VIPER` to that checkout and `BAMI_SAVED_RUN` to the recovered directory
for run `01M9T4BSFRVMK5YZMV0935DDT6`, including the original `gpu`
records and `stages` payload. The offline test requires both.

```bash
export PYTHONPATH="$VIPER/src:$PWD/src"
export VIPER_CHECKER="$VIPER/lean/.lake/build/bin/probe"
(cd "$VIPER/lean" && lake build probe)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
uv run --locked python -m pytest -q tests/programs
uv run --locked python scripts/verify_center_cosine.py \
    "$BAMI_SAVED_RUN" "$HOME/verified-diagnostics" \
    --checker "$VIPER_CHECKER" --sha256 "$APPROVED_CHECKER_SHA256" \
    --policy bitwise --all-pairs
```

Supply the independently trusted digest of the checker build for this host.
The command prints the saved `reference.json` and `diagnostic.svg` paths.
Open the SVG in a browser to inspect each measured pair. BAMI renders the
verified record after reload, without rescoring. Use `--repetitions N` to
repeat the entire selection and preserve every occurrence. Keep the frozen
plan and reference in trusted storage separate from the measurement payload.
`bitwise` requires exact binary64 parity. `absolute` requires agreement
within 10⁻¹². `attribution` makes a provenance claim only. Every policy
requires aligned inputs, correct original rows and valid execution evidence.

The [integration tests](tests/programs/test_bound_cosine.py) independently
compare the 171 distinct pairs with a direct float64 computation, reject
substitutions and check full lookup coverage separately from the saved pair.

The [saved comparison matrix](reports/verified-centers-2026-12-15/README.md)
shows all 171 scores from the bitwise run.
