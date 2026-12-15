#!/usr/bin/env bash
# Run from the locked BAMI root, with the recovered fit and VIPER Lean sources.
set -euo pipefail
: "${BAMI_SAVED_RUN:?Set the recovered run directory}"
: "${VIPER_LEAN:?Set the absolute path to the pinned VIPER lean directory}"
: "${OUT:?Set a fresh directory for test records}"
test "$(command -v python)" = "$PWD/.venv/bin/python"
export VIPER_CHECKER="$PWD/.venv/bin/viper-probe"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
test -x "$VIPER_CHECKER"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
export OUT
d="$(mktemp -d)"
cp "$(dirname "$0")"/*.{py,lean} "$(dirname "$0")"/{lean-toolchain,lakefile.toml} "$d"
cp -R src "$d/"
cp "$d/portable_metric.py" "$d/src/bami/diagnostics/center_cosine.py"
export PYTHONPATH="$d/src"
cd "$d"
mkdir proofsrc
cp -R "$VIPER_LEAN"/{Resolution.lean,Artifact,Profiles} proofsrc/
lake build
export LEAN_PATH="$d/proofsrc:$d/.lake/build/lib/lean:$d"
(
    cd proofsrc
    for u in Resolution Artifact/Core Artifact/Keyed Artifact/Batch Profiles/ControlFit; do
        lean -o "$u.olean" "$u.lean"
    done
)
for u in Nearest BoundCosine Examples; do
    lean -o "$u.olean" "$u.lean"
done
lake env leanchecker -v Bounds Binary64 Rounding Cosine Main BoundCosine Nearest Examples
python compare.py > "$OUT/standalone.json"
for i in 1 2 3 4;do
    python pilot.py > "$OUT/pilot-$i.json"
done
echo "Records in $OUT. Temporary build in $d."
