"""Compare raw score words, bindings and plotted labels from two independent runs."""

import json
import struct
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET


def results(host, policy):
    (pointer,) = Path(host, "saved-" + policy).glob("*/reference.json")
    ref = json.loads(pointer.read_bytes())
    data = next(pointer.parent.rglob("observations.json")).read_bytes()
    assert sha256(data).hexdigest() == ref["identity"]["sha256"]
    record = json.loads(data)
    assert record["plan"] == json.loads(pointer.with_name("plan.json").read_bytes())
    assert record["plan"]["policy"] == policy
    assert (
        record["measurement"]["observations"] == record["verification"]["observations"]
    )
    rows = record["measurement"]["observations"]
    svg = ET.parse(pointer.with_name("diagnostic.svg")).getroot()
    assert svg.attrib["data-execution"] == ref["authorization"]["measurement"]
    words = []
    for i, (r, g) in enumerate(zip(rows, svg.findall("{*}g"), strict=True)):
        assert r["ordinal"] == i == int(g.attrib["data-ordinal"])
        assert g.attrib["data-field"] == r["field"]
        value = r["outcome"]["value"]
        assert g.findtext("{*}text[@class='score']") == repr(value)
        words.append(struct.pack(">d", value))
    assert len(rows) == 171
    print(
        host,
        policy,
        "13/15",
        rows[105]["outcome"]["value"],
        sha256(b"".join(words)).hexdigest(),
    )
    return [(r["field"], r["binding"]) for r in rows], words


local, exact = [], []
for host in (".", "linux"):
    bindings, words = results(host, "bitwise")
    pairs, certified = results(host, "portable_cosine")
    assert pairs == bindings
    print(
        "different from host BLAS",
        sum(a != b for a, b in zip(words, certified, strict=True)),
    )
    local.append(words)
    exact.append((pairs, certified))
assert exact[0] == exact[1]
print("cross-host BLAS differences", sum(a != b for a, b in zip(*local, strict=True)))
