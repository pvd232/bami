"""Build the saved-fit checker with `uv run --locked python -m bami.diagnostics.checker`."""

import platform
import subprocess
import tarfile
from hashlib import file_digest
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from viper.references import FileIdentity

ROOT = Path(__file__).resolve().parents[3]
BINARY = ROOT / ".venv/bin/viper-probe"
# The archived saved-fit evidence was certified by this exact checker.
# Newer VIPER releases use a separate toolchain for portable arithmetic.
PROBE_REVISION = "530f34701ec74f22410120ba92fb415d94f57782"
PROBE_ARCHIVE = f"https://github.com/pvd232/viper/archive/{PROBE_REVISION}.tar.gz"
PROBE_SHA256 = "fe0b635d6199dbca8233070540de8287a9c474d950a20ec63757bf9ed649c655"
PINS = {
    ("Linux", "x86_64"): FileIdentity(
        bytes=5702664,
        sha256="ec37c9a5ba147af5d1f2630161e4e130bf2cc5478f56e67185a80cfbfcc43cb0",
    ),
    ("Darwin", "arm64"): FileIdentity(
        bytes=2583376,
        sha256="205f13a17752eb60bad75ef1d1197b912ebf43e2207fa2d017032c640f995bb7",
    ),
}


def checker_pin() -> FileIdentity:
    """Give VIPER an independent identity to check before launching the process."""
    if version("viper-provenance") != "0.7.6b5":
        raise RuntimeError("Use the locked VIPER environment for this diagnostic")
    host = platform.system(), platform.machine()
    if host not in PINS:
        raise RuntimeError(f"Missing approved checker for {host}")
    return PINS[host]


def install() -> None:
    """Build only from the hash-locked VIPER source and verify before installation."""
    pin = checker_pin()
    BINARY.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=BINARY.parent) as tmp:
        archive = Path(tmp) / "viper.tar.gz"
        with urlopen(PROBE_ARCHIVE, timeout=60) as response:
            archive.write_bytes(response.read())
        with archive.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != PROBE_SHA256:
                raise ValueError(
                    "Saved-fit checker source differs from its pinned archive"
                )
        with tarfile.open(archive) as source:
            source.extractall(tmp, filter="data")
        (lean,) = Path(tmp).glob("viper-*/lean")
        subprocess.run(["lake", "build", "probe"], cwd=lean, check=True)
        built = lean / ".lake/build/bin/probe"
        with built.open("rb") as stream:
            if (
                built.stat().st_size != pin.bytes
                or file_digest(stream, "sha256").hexdigest() != pin.sha256
            ):
                raise ValueError(
                    "Built checker differs from the approved platform build"
                )
        built.replace(BINARY)
    print(BINARY, pin.sha256)


if __name__ == "__main__":
    install()
