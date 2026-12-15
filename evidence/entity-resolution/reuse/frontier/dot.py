"""Compare separately identified checker builds against one frozen claim stream."""

import hashlib
import json
import os
import struct
from io import BytesIO
from itertools import combinations
from pathlib import Path
from time import perf_counter_ns

import numpy as np
from bami.diagnostics.checker import BINARY, checker_pin
from bami.diagnostics.portable_cosine import _propose
from bami.diagnostics.saved_fit import recover
from viper._entity_probe import Probe, ResolutionError
from viper._entity_resolution import packed_source
from viper.references import FileIdentity

producer, _, _, raw = recover(Path(os.environ["BAMI_SAVED_RUN"]))
source = packed_source(producer, raw)

with np.load(BytesIO(raw)) as data:
    keys = data["retained_cluster_ids"].tolist()
    xs = data["programs"]
words, claims = bytearray(), bytearray()
for i, j in combinations(range(len(keys)), 2):
    word = struct.pack(">d", _propose(xs[i].tobytes(), xs[j].tobytes()))
    words.extend(word)
    w = int.from_bytes(word, "big")
    claims.extend(struct.pack("<IIIIIQQ", keys[i], i, keys[j], j, 0, w, w))

digest = hashlib.sha256(words).hexdigest()
assert len(words) == 171 * 8
assert digest == "ba6912ba1fcf1a490d6119cfe4101552271a99cd477b4a4a3853115f0c26b42e"
candidate = Path(os.environ["CANDIDATE"])
pins = {
    "original": (BINARY, checker_pin()),
    "candidate": (candidate, FileIdentity.from_bytes(candidate.read_bytes())),
}
claims = bytes(claims)


if __name__ == "__main__":
    for name in (
        "original",
        "candidate",
        "candidate",
        "original",
        "candidate",
        "original",
        "original",
        "candidate",
    ):
        binary, pin = pins[name]
        times = []
        for _ in range(4):
            probe = Probe(binary, pin)
            start = perf_counter_ns()
            probe.portable(source, claims, 171)
            times.append((perf_counter_ns() - start) / 1e6)
        print(
            json.dumps(dict(build=name, sha=pin.sha256, scores=digest, ms=times)),
            flush=True,
        )

    wrong = bytearray(claims)
    wrong[20] ^= 1
    wrong[28] ^= 1
    for binary, pin in pins.values():
        try:
            Probe(binary, pin).portable(source, bytes(wrong), 171)
        except ResolutionError:
            continue
        raise AssertionError("synchronized one-bit corruption accepted")
