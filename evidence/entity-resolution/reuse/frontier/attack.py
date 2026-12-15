"""Exercise extreme and mixed-scale binary32 pairs against the pinned compiled checker."""

import hashlib
import os
from pathlib import Path
import random
import struct

import numpy as np
from viper.references import FileIdentity
from bami.diagnostics.portable_cosine import _propose
from tests.test_entity_resolution import _fit, _source
from viper._entity_probe import Probe, ResolutionError
from viper._entity_resolution import packed_source
from viper.diagnostics import ZeroNorm

BINARY = Path(os.environ["CANDIDATE"])
PIN = FileIdentity.from_bytes(BINARY.read_bytes())
rng = random.Random(1215)
max32 = 0x7F7FFFFF
words = [
    [0, 0, 0],
    [0x80000000, 0, 0],
    [1, 0, 0],
    [1 << 31 | 1, 0, 0],
    [0, max32, 1],
    [1, max32, 1],
    [max32, max32, 1],
    [max32, max32 | (1 << 31), 1],
    [1, 1, 1],
    [max32, 0, 0],
    [0, max32 | (1 << 31), 1],
    [0x800000, 1, 0],
]
for _ in range(52):
    words.append([rng.randint(0, max32) | rng.randrange(2) << 31 for _ in range(3)])
rows = np.array(words, dtype="<u4")
keys = tuple(1000 + 7 * i for i in range(len(rows)))
fit = _fit(keys=keys, words=rows)
source = packed_source(_source(fit), fit.read_bytes())
claims = bytearray()
encoded = struct.Struct("<IIIIIQQ")
wrong = []
zero = 0
for i, x in enumerate(rows):
    for j, y in enumerate(rows):
        if i == j:
            continue
        try:
            w = int.from_bytes(
                struct.pack(">d", _propose(x.tobytes(), y.tobytes())), "big"
            )
            flag = 0
            if j == 7 and 8 <= i < 24:
                wrong.append(encoded.pack(keys[i], i, keys[j], j, 0, w ^ 1, w ^ 1))
        except ZeroNorm:
            w, flag = 0, 1
            zero += 1
        claims.extend(encoded.pack(keys[i], i, keys[j], j, flag, w, w))
with Probe(BINARY, PIN) as probe:
    probe.portable(source, bytes(claims), len(claims) // encoded.size)
assert len(wrong) == 16
for item in wrong:
    try:
        Probe(BINARY, PIN).portable(source, item, 1)
    except ResolutionError:
        continue
    raise AssertionError("corrupted word accepted")
print(
    "checked",
    len(claims) // encoded.size,
    "zero norm",
    zero,
    "rejected",
    len(wrong),
    hashlib.sha256(claims).hexdigest(),
)
