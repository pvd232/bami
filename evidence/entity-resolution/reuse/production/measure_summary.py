"""Report medians across four session medians. Cold is the first request."""

import json
from pathlib import Path
from statistics import median

for host in ("mac", "linux"):
    path = Path(host + "-final.jsonl")
    if not path.exists():
        path = Path("linux") / path
    if not path.exists():
        continue
    runs = [json.loads(row) for row in path.read_text().splitlines()]
    for policy in ("bitwise", "portable_cosine"):
        sub = [row for row in runs if row["policy"] == policy]
        if not sub:
            continue
        assert len(set(r["digest"] for r in sub)) == 1
        vals = [[median(col) for col in zip(*r["steps"][1:])] for r in sub]
        print(
            host,
            policy,
            "sessions",
            len(vals),
            "cold",
            round(median(r["steps"][0][-1] for r in sub), 3),
            "warm",
            [round(median(x), 3) for x in zip(*vals)],
            "by run",
            [round(x[-1], 2) for x in vals],
            sub[0]["digest"][:10],
        )


def rows(name):
    path = Path(name + ".jsonl")
    if not path.exists():
        path = Path("linux") / path
    return [json.loads(line) for line in path.read_text().splitlines()]


for host in ("mac", "linux"):
    data = rows(host + "-portable")
    assert len(data) == 4
    print(host, "wall / main thread, ms")
    for key in data[0]["ms"]:
        print(key, *[round(median(r["ms"][key][j] for r in data), 3) for j in range(2)])
for mode in ("shared", "separate", "free"):
    data = [
        r
        for addr, r in zip(rows("addresses"), rows("placement"), strict=True)
        if addr["mode"] == mode
    ]
    totals = [median(step[-1] for step in r["steps"][1:]) for r in data]
    print(mode, len(data), round(median(totals), 3), [round(t, 2) for t in totals])

for host in ("mac", "linux"):
    for width in (4, 8):
        batch = [r for r in rows(host + "-groups") if r["group"] == width]
        assert all(
            r["words"] == 342 * (32 + width)
            and r["digest"] == rows("mac-portable")[0]["digest"]
            for r in batch
        )
        per = [median(step[-1] for step in r["steps"][1:]) / width for r in batch]
        print(
            host,
            width,
            len(batch),
            "per owner",
            round(median(per), 3),
            "warm group",
            round(median(per) * width, 3),
        )
