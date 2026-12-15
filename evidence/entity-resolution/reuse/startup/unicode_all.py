"""Compare the escaped and UTF-8 form of every Unicode scalar on the wire."""

import json
import os
from pathlib import Path

from viper._entity_probe import Probe, ResolutionError
from viper.references import FileIdentity


def encode(role, ascii_only):
    return json.dumps(
        ["metric/float64/v1", [role], 1, "Point", "allow_aliases"],
        ensure_ascii=ascii_only,
    ).encode()


def main():
    binary = Path(os.environ["VIPER_CHECKER"])
    identity = FileIdentity(
        bytes=binary.stat().st_size,
        sha256=os.environ["APPROVED_CHECKER_SHA256"],
    )
    scalars = blocks = rejected = 0
    for start in range(0, 0x110000, 16384):
        role = "".join(
            chr(i) for i in range(start, start + 16384) if not 0xD800 <= i <= 0xDFFF
        )
        expected = encode(role, True)
        roles = json.dumps([[[role, 2**64 - 1]]], ensure_ascii=False).encode()
        Probe(binary, identity).check(expected, encode(role, False), roles, "signature")
        blocks += 1
        scalars += len(role)
        # Keep the same number of characters and switch only the last one.
        wrong = role[:-1] + role[-2]
        try:
            Probe(binary, identity).check(
                expected, encode(wrong, False), roles, "signature"
            )
        except ResolutionError as exc:
            if "rejected evidence" not in str(exc):
                raise
            rejected += 1
    assert scalars == 0x110000 - 2048 and rejected == blocks == 68
    print(json.dumps({"scalars": scalars, "blocks": blocks, "rejected": rejected}))


if __name__ == "__main__":
    main()
