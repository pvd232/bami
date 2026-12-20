"""Ensure fresh checkouts test the current native sources."""

from pathlib import Path

import pytest

from bami.solvers.exact import BIN
from scripts.solvers.verify import ROOT, build


@pytest.fixture(scope="session", autouse=True)
def native_tools():
    """Build both executables together whenever the project sources changed."""
    binaries = [BIN / "exact_nnls", BIN / "check_nnls"]
    sources = [
        ROOT / name
        for name in (
            "lean/Bami/ExactNNLS.lean",
            "lean/Bami/Solvers.lean",
            "scripts/solvers/exact_nnls.cpp",
            "scripts/solvers/verify.py",
        )
    ]
    if not all(Path.is_file(path) for path in binaries) or min(
        p.stat().st_mtime for p in binaries
    ) < max(p.stat().st_mtime for p in sources):
        build()
