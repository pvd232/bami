"""Produce rational NNLS witnesses and require independent Lean acceptance.

The C++ process owns the Gram matrix for one bank. The checker receives
the original program matrix and cell inputs as binary32 bit patterns from Python.
Each accepted batch preserves input order and may be persisted for replay.
"""

import subprocess
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.optimize import nnls

BIN = Path(__file__).resolve().parents[3] / "lean/.lake/build/bin"


def _line(values):
    return (" ".join(map(str, values)) + "\n").encode("ascii")


def _words(values):
    """Reject silent casts and canonicalize both IEEE zero signs to +0."""
    if (
        values.dtype != np.float32
        or not np.isfinite(values).all()
        or (values < 0).any()
    ):
        raise ValueError("expected finite nonnegative binary32 coordinates")
    return np.abs(values).view(np.uint32)


def replay(decoder, x, certificates, rounded):
    """Require one KKT witness and k correct binary64 words per row.

    Each certificate contains the denominator followed by k numerators.
    Lean decodes raw binary32 words and recomputes gradients from residuals.
    A nonzero exit or partial count invalidates the whole batch.
    """
    p, k = decoder.shape
    n = len(x)
    if (
        x.shape != (n, p)
        or len(certificates) != n
        or rounded.shape != (n, k)
        or rounded.dtype != np.float64
        or not n
    ):
        raise ValueError("invalid replay axes")
    message = bytearray(_line((p, k, n)))
    for col in _words(decoder).T:
        message.extend(_line(col.tolist()))
    for row, cert, words in zip(
        _words(x), certificates, rounded.view(np.uint64), strict=True
    ):
        message.extend(_line(row.tolist()))
        message.extend(cert + b" " + _line(words.tolist()))
    result = subprocess.run(
        [BIN / "check_nnls"], input=message, capture_output=True, check=False
    )
    if result.returncode or result.stdout != f"accepted {n}\n".encode():
        raise ValueError(f"Lean rejected NNLS batch: {result.stderr.decode()}")


def propose(decoder, device):
    """Return an approximate support finder. Its coefficients serve diagnostics."""
    if device == "cpu":
        matrix = decoder.astype(float)
        return lambda x: np.stack([nnls(matrix, row.astype(float))[0] for row in x])
    from bami.solvers.nnls import prepare_dense_nnls, solve_dense_nnls

    kernel = prepare_dense_nnls(decoder, device=device)
    return lambda x: (
        solve_dense_nnls(x, kernel, max_iterations=256, tolerance=1e-5).coefficients
    )


@contextmanager
def solver(decoder, workers):
    """Yield a batch solver bound to an immutable features-by-programs decoder.

    Input rows and supports must align. Output contains the checked binary64
    matrix, replayable decimal witnesses and repair/timing diagnostics.
    """
    decoder = decoder.copy(order="C")
    p, k = decoder.shape
    if not (1 <= k <= min(p, 32) and p <= 4096 and 1 <= workers <= 256):
        raise ValueError("unsupported decoder dimensions or worker count")
    words = _words(decoder)
    with subprocess.Popen(
        [BIN / "exact_nnls"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:

        def batch(x, proposal):
            n = len(x)
            if (
                not 1 <= n <= 8192
                or x.shape != (n, p)
                or proposal.shape != (n, k)
                or not np.isfinite(proposal).all()
            ):
                raise ValueError("invalid NNLS batch")
            start = perf_counter()
            masks = (proposal > 0).astype(np.uint32) @ (
                1 << np.arange(k, dtype=np.uint32)
            )
            proc.stdin.write(
                np.array([n], np.uint32).tobytes()
                + masks.tobytes()
                + _words(x).tobytes()
            )
            proc.stdin.flush()
            h = np.empty((n, k), np.float64)
            certificates = []
            repairs = 0
            for i in range(n):
                line = proc.stdout.readline().strip()
                if not line or line.startswith(b"ERROR"):
                    raise ValueError(f"exact solve failed at batch row {i}: {line!r}")
                count, cert = line.split(b" ", 1)
                repairs += int(count)
                d, *z = map(int, cert.split())
                if d <= 0 or len(z) != k:
                    raise ValueError("invalid rational solution")
                # Python divides integers directly. Lean independently checks
                # the resulting words, including tie decisions and underflow.
                h[i] = [v / d for v in z]
                certificates.append(cert)
            recovered = perf_counter()
            replay(decoder, x, certificates, h)
            return (
                h,
                certificates,
                {
                    "repairs": repairs,
                    "recovery_s": recovered - start,
                    "replay_s": perf_counter() - recovered,
                    "max_proposal_error": float(np.max(np.abs(proposal - h))),
                },
            )

        try:
            proc.stdin.write(
                np.array([p, k, workers], np.uint32).tobytes() + words.tobytes()
            )
            proc.stdin.flush()
            yield batch
            proc.stdin.write(bytes(4))
            proc.stdin.flush()
            if proc.wait():
                raise ValueError("exact solver exited unsuccessfully")
        finally:
            if proc.poll() is None:
                proc.kill()
