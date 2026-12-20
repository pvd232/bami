"""Gate annotation publication on an independent checker of the serialized bytes."""

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

VERIFIED = "BAMI_ANNOTATIONS_VERIFIED"


def run_checked(command: list[str], root: Path) -> str:
    """Return the subprocess's output only after successful completion."""
    result = subprocess.run(
        command, check=False, cwd=root, capture_output=True, text=True
    )
    if result.returncode:
        raise ValueError(f"Annotation verification rejected: {result.stderr.strip()}")
    return result.stdout


def verify_candidate(
    candidate: bytes,
    *,
    catalog: bytes,
    hgnc: bytes,
    uniprot: list[bytes],
    decoder: bytes,
    checker: bytes,
) -> None:
    """Require both isolated decoders and the compiled Lean checker to accept.

    The immutable candidate bytes passed here are the bytes subsequently
    published. The temporary files expose only the declared artifact contents.
    Raise ValueError for any rejection or missing acceptance token.
    """
    with TemporaryDirectory(prefix="bami-annotation-check-") as directory:
        root = Path(directory)
        paths = {
            "candidate.npz": candidate,
            "catalog.json": catalog,
            "hgnc.json": hgnc,
            "decode.py": decoder,
            "verifyAnnotations": checker,
            **{f"chunk_{i:03}.tsv": chunk for i, chunk in enumerate(uniprot)},
        }
        for name, contents in paths.items():
            (root / name).write_bytes(contents)
        executable = root / "verifyAnnotations"
        executable.chmod(0o700)

        # The decoder uses only the interpreter's standard library. Lean
        # receives source files rather than Python's interpreted memberships.
        run_checked(
            [
                sys.executable,
                "-I",
                "-S",
                "decode.py",
                "candidate.npz",
                "axes.json",
                "matrix.bin",
            ],
            root,
        )
        receipt = run_checked(
            [
                str(executable),
                "catalog.json",
                "hgnc.json",
                "axes.json",
                "matrix.bin",
                *(f"chunk_{i:03}.tsv" for i in range(len(uniprot))),
            ],
            root,
        )
        if receipt.strip() != VERIFIED:
            raise ValueError("Missing Lean verification acceptance token")
