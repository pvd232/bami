"""Benchmark a private copy with a one-plan serialization memo."""

import shutil
import sys
from pathlib import Path

import viper

base = Path(sys.argv[1])
src = Path(viper.__file__).parent
for name in ("baseline", "memo"):
    dest = base / name / "viper"
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__"))
file = base / "memo/viper/_diagnostic.py"
data = file.read_text()
target = "    return FileIdentity.from_bytes(canonical_json_bytes(value)).sha256"
assert data.count(target) == 1
file.write_text(
    data.replace(
        target,
        """    global _last
    serialized = value.model_dump_json()
    prior = _last
    if prior is not None and prior[0] == serialized:
        return prior[1]
    result = FileIdentity.from_bytes(canonical_json_bytes(value)).sha256
    _last = serialized, result
    return result


_last: tuple[str, str] | None = None""",
    )
)
