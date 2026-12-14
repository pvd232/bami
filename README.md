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
