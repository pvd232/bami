"""Build the saved-fit checker with `uv run --locked python -m bami.diagnostics.checker`."""

import platform
import subprocess
import tarfile
import tomllib
from hashlib import file_digest
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from viper.references import FileIdentity

ROOT = Path(__file__).resolve().parents[3]
BINARY = ROOT / ".venv/bin/viper-probe"
PINS = {
    ("Linux", "x86_64"): FileIdentity(
        bytes=5702224,
        sha256="dafd29a61540426bf5488753e00e4a232d512c4558a89a68b72088a70ffee576",
    ),
    ("Darwin", "arm64"): FileIdentity(
        bytes=2582944,
        sha256="64058c4251a1c391fcd4117c32fd3e4c99f5c7e8c3540f5d297251b380555d6e",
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
    packages = tomllib.loads((ROOT / "uv.lock").read_text())["package"]
    (viper,) = (p for p in packages if p["name"] == "viper-provenance")
    BINARY.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=BINARY.parent) as tmp:
        archive = Path(tmp) / "viper.tar.gz"
        with urlopen(viper["source"]["url"], timeout=60) as response:
            archive.write_bytes(response.read())
        with archive.open("rb") as stream:
            if (
                "sha256:" + file_digest(stream, "sha256").hexdigest()
                != viper["sdist"]["hash"]
            ):
                raise ValueError("VIPER source differs from uv.lock")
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
