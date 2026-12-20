"""Replay exact, representable Python solver witnesses through VIPER and Lean."""

from pathlib import Path
from shutil import copyfile

import numpy as np
import torch
from viper._lean_replay import verify

from bami.solvers.nnls import prepare_dense_nnls, solve_dense_nnls
from bami.solvers.randomized_svd import randomized_right_singular_vectors
from bami.solvers.ridge import encode_ridge, prepare_ridge_encoder


def _rat(value: float) -> str:
    """Serialize the exact binary value without decimal rounding."""
    numerator, denominator = float(value).as_integer_ratio()
    if denominator == 1:
        return f"({numerator} : Rat)"
    return f"(({numerator} : Rat) / {denominator})"


def _fixture(device: str) -> str:
    """Send the actual two-coordinate outputs to the independent specification."""
    b = np.eye(2, dtype=np.float32)
    y = np.array([[2.0, -4.0]], dtype=np.float32)
    h = solve_dense_nnls(
        y, prepare_dense_nnls(b, device=device), max_iterations=3, tolerance=1e-6
    ).coefficients[0]
    z = encode_ridge(y, prepare_ridge_encoder(b, ridge=1.0, device=device))[0]
    # A one-dimensional coordinate plane makes both signs valid witnesses.
    svd = randomized_right_singular_vectors(
        np.diag([4.0, 0.0]).astype(np.float32),
        rank=1,
        oversample=1,
        power_iterations=0,
        batch_rows=2,
        random_seed=7,
        device=device,
    )
    q = svd.right_vectors[:, 0]
    return f"""
namespace {device.upper()}
def axis := [false,true]
def eye (i j : Bool) : Rat := if i == j then 1 else 0
def row (i : Bool) : Rat := if i then -4 else 2
def h (i : Bool) : Rat := if i then {_rat(h[1])} else {_rat(h[0])}
def z (i : Bool) : Rat := if i then {_rat(z[1])} else {_rat(z[0])}
def q (i : Bool) : Rat := if i then {_rat(q[1])} else {_rat(q[0])}

theorem projected : kkt h (gradient axis axis eye row h) := by
  intro j
  cases j <;> simp [gradient, decode, axis, total, eye, row, h, z] <;> grind

theorem ridgeNormal (j : Bool) : gradient axis axis eye row z j + 1 * z j = 0 := by
  cases j <;> simp [gradient, decode, axis, total, eye, row, h, z] <;> grind

theorem singular : energy axis q = 1 ∧ 16 * q false * q false = 16 ∧
    {_rat(svd.singular_values[0])} = 4 := by
  simp [energy, axis, total, q] <;> grind
end {device.upper()}
"""


def test_returned_witnesses(tmp_path: Path) -> None:
    """Replay all available devices together without mutating the source tree."""
    lean = Path(__file__).resolve().parents[2] / "lean"
    (tmp_path / "Bami").mkdir()
    for name in ("lakefile.toml", "lean-toolchain", "Bami/Solvers.lean"):
        copyfile(lean / name, tmp_path / name)
    devices = ["cpu", "cuda"] if torch.cuda.is_available() else ["cpu"]
    source = "import Bami.Solvers\nopen Bami.Solvers\n" + "".join(
        _fixture(d) for d in devices
    )
    (tmp_path / "Bami/Witnesses.lean").write_text(source)
    verify(tmp_path, ["Bami.Solvers", "Bami.Witnesses"])
