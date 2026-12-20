"""Build the independent CPU solver and replay project proofs via VIPER.

    python scripts/hopfield/verify.py

Use the sibling VIPER checkout pinned by pyproject.toml. GMP_PREFIX can
point at a nonstandard GMP installation.
"""

import os
import subprocess
import sys
from pathlib import Path

from viper._binaries import proof_modules
from viper._lean_replay import verify

ROOT = Path(__file__).resolve().parents[2]


def build() -> None:
    """Require the verified Portable modules shipped with the active VIPER."""
    lean = ROOT / "lean"
    # 1. Verify the portable arithmetic used by the native checker.
    project = proof_modules().parents[3]
    if not (project / "Portable/Encoder.lean").is_file():
        raise ValueError("Use the VIPER source checkout for the native checker")
    verify(
        project,
        [
            "Portable.Binary32",
            "Portable.Rounding",
            "Portable.Binary64",
            "Portable.Encoder",
        ],
    )
    # 2. Lake overwrites LEAN_PATH. Expose the installed VIPER modules in its
    # ignored build tree, without vendoring a second copy of the encoder.
    link = lean / ".lake/build/lib/lean/Portable"
    link.parent.mkdir(parents=True, exist_ok=True)
    source = (proof_modules() / "Portable").resolve(strict=True)
    if not link.exists():
        link.symlink_to(source, target_is_directory=True)
    if link.resolve() != source:
        raise ValueError("Stale VIPER modules in Lean build directory")
    verify(
        lean,
        [
            "Bami.Annotations",
            "Bami.GeneCatalog",
            "Bami.GenePartitions",
            "Bami.Solvers",
            "Bami.ExactNNLS",
        ],
        verbose=True,
    )
    from viper.metrics import compile_many

    from bami.hopfield.retrieval import fit_mse, tune_mean

    compile_many(fit_mse, tune_mean)
    (lean / ".lake/build/bin").mkdir(exist_ok=True)
    # 3. Compile the same Portable sources as the replayed modules. This runner
    # uses the pinned source checkout of VIPER, including its Lake build tree.
    ir = lean / ".lake/build/ir/Bami"
    portable = source.parents[2] / "ir/Portable"
    subprocess.run(
        [
            "lake",
            "env",
            "leanc",
            "-O3",
            "-o",
            ".lake/build/bin/check_nnls",
            str(ir / "Solvers.c"),
            str(ir / "ExactNNLS.c"),
            *(
                str(portable / f"{name}.c")
                for name in ("Binary32", "Rounding", "Binary64", "Encoder")
            ),
        ],
        cwd=lean,
        check=True,
    )
    # 4. Build the GMP producer separately from the checker.
    prefix = Path(
        os.environ.get(
            "GMP_PREFIX",
            "/opt/homebrew/opt/gmp" if sys.platform == "darwin" else "/usr",
        )
    )
    out = lean / ".lake/build/bin/exact_nnls"
    out.parent.mkdir(exist_ok=True)
    subprocess.run(
        [
            "c++",
            "-O3",
            "-std=c++17",
            "-pthread",
            "-isystem",
            str(prefix / "include"),
            f"-L{prefix}/lib",
            str(Path(__file__).with_name("exact_nnls.cpp")),
            "-lgmpxx",
            "-lgmp",
            "-o",
            str(out),
        ],
        check=True,
    )


if __name__ == "__main__":
    build()
