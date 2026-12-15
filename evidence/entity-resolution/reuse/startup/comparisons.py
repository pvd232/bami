"""Check frame decisions against the expected verdict and both Lean binaries."""

import json
import os
import random
import subprocess
from pathlib import Path

nonce = b"f" * 32
rng = random.Random(1215)


def verdict(binary, mode, channels):
    proc = subprocess.run(
        [binary, "--" + mode],
        input=b"\n".join((nonce, *channels, b"")),
        timeout=10,
        capture_output=True,
        check=False,
    )
    assert not proc.stderr and proc.returncode in (0, 1)
    assert proc.stdout == (b"" if proc.returncode else b"ACCEPT " + nonce + b"\n")
    return proc.returncode == 0


def frames():
    for _ in range(64):
        # Equal Unicode scalar sequences encoded independently on each channel.
        alphabet = [chr(k) for k in range(32)] + list('ñ"\\/😼µ\u2028\U0010ffff')
        role = "".join(rng.choices(alphabet, k=12)) + chr(rng.randrange(65536, 1114112))
        signature = ["metric/float64/v1", [role], 1, "Point", "allow_aliases"]
        src = json.dumps(signature).encode()
        obs = json.dumps(signature, ensure_ascii=False).encode()
        for suffix in ("", "x"):
            keys = [[[role + suffix, rng.getrandbits(64)]]]
            yield "signature", (src, obs, json.dumps(keys).encode()), not suffix
    for _ in range(32):
        n = rng.randrange(1, 0x7FF0000000000000)
        for m in (n, n + 1):
            args = json.dumps([[0, n, m], [1, None, None]]).encode()
            yield "compare", (b"bitwise", b"binary64/v1", args), m == n
    for invalid in (b"00", b"-0", b"0.0", b"0e0", b"0,", b"false", b"{}", b""):
        yield (
            "compare",
            (b"bitwise", b"binary64/v1", b"[[0,0," + invalid + b"]]"),
            False,
        )
    for bad in (b"\x01", rb"\q", rb"\u00XX", rb"\ud800", rb"\udc00", rb"\ud800\u0000"):
        sig = b'["metric/float64/v1",["' + bad + b'"],1,"Point","allow_aliases"]'
        yield "signature", (sig, sig, b'[[["' + bad + b'",1]]]'), False


if __name__ == "__main__":
    files = (Path(os.environ["VIPER_CHECKER"]), Path(os.environ["COMPACT"]))
    passed = rejected = 0
    for mode, data, expected in frames():
        a, b = (verdict(p, mode, data) for p in files)
        assert a == b == expected, (mode, data, expected, a, b)
        passed += expected
        rejected += not expected
    print(json.dumps({"accepted": passed, "rejected": rejected}))
