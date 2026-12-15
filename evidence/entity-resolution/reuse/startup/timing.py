"""Time checker authentication and one fresh comparison in alternating order."""

import json
import os
import time
from pathlib import Path

from viper._entity_probe import Probe
from viper.references import FileIdentity

src = Path(os.environ["VIPER_CHECKER"])
other = Path(os.environ["COMPACT"])
pins = {p: FileIdentity.from_bytes(p.read_bytes()) for p in (src, other)}
assert (
    pins[src].sha256
    == "bf4c9eb0d34bf1444e12846d76e43f8b0e6f59e4509850d174687f81c2b9c10b"
)
assert (
    pins[other].sha256
    == "fd56a09be5601e98369c48fcc3be42be1f280e2b64cf1d24640f785bef972e86"
)
out = []
for i in range(8):
    for p in (src, other) if i % 2 else (other, src):
        t = time.perf_counter()
        probe = Probe(p, pins[p])
        u = time.perf_counter()
        probe.check(b"bitwise", b"binary64/v1", b"[[0,0,0]]", "compare")
        v = time.perf_counter()
        out.append(
            {
                "name": "probe" if p == src else "slim",
                "bytes": pins[p].bytes,
                "digest": pins[p].sha256,
                "verify": 1000 * (u - t),
                "launch_compare": 1000 * (v - u),
            }
        )
print(json.dumps(out))
