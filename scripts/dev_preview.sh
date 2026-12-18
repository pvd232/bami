#!/bin/sh
# Run BAMI with the adjacent VIPER developer checkout, including subprocesses.
# From the BAMI root run ./scripts/dev_preview.sh -m pytest tests/programs/test_restart_batch.py
# Set VIPER_SOURCE for a different VIPER checkout. Use the revision pinned in pyproject.toml.
set -eu
cd "$(dirname "$0")/.."
root=$PWD
src=${VIPER_SOURCE:-../viper-numpy}
if [ -z "${VIPER_SOURCE:-}" ] && [ ! -d "$src" ]; then src=../viper; fi
src=$(cd "$src" && pwd)
test -f "$src/src/viper/_metric_records.py" || { echo "Set VIPER_SOURCE to the VIPER metric preview checkout." >&2; exit 1; }

# 1. Use BAMI's dependencies and put both matching source trees first.
if [ ! -x .venv/bin/python ]; then uv sync --locked; fi
. .venv/bin/activate
test "$(command -v python)" = "$root/.venv/bin/python"
export PYTHONPATH="$src/src:$root/src${PYTHONPATH:+:$PYTHONPATH}"

# 2. Lake reuses current builds and refreshes stale checker dependencies.
(cd "$src/lean" && lake build verifyPortableOutput) >&2
(cd lean && lake build restartScores) >&2
# The exact arithmetic helper is optional on machines without clang.
if command -v clang >/dev/null; then
    python -c 'from viper import _portable_radix as r
if r._target() and r._LIB is None:
    r._build()' >&2
fi
exec python "$@"
