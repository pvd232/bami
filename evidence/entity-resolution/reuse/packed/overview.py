"""Format the archived bitwise result as a triangular chart, in recorded order."""

import json
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET

run = "01M9WDRCT8PK2A5E7Q05GQG56C"
parent = Path("report-bitwise") / run
payload = (
    parent / "attempts/1/inspect_control_programs/observations.json"
).read_bytes()
assert (
    sha256(payload).hexdigest()
    == "01cd39eea953b58340a096ba569a27b713b103ec95391193a6bb5a281f41faae"
)
record = json.loads(payload)
origin = record["measurement"]
rows = origin["observations"]
assert rows == record["verification"]["observations"]
assert record["plan"]["policy"] == "bitwise"
assert all(obs["ordinal"] == index for index, obs in enumerate(rows))
assert all(obs["binding"][0][2] < obs["binding"][1][2] for obs in rows)
assert len({(r["binding"][0][2], r["binding"][1][2]) for r in rows}) == 171
axis = {i: k for row in rows for _, k, i in row["binding"]}
scores = sorted((v["outcome"]["value"], v["ordinal"]) for v in rows)
assert len(axis) == 19 and len(scores) == 171
assert [v[1] for v in rows[scores[-1][1]]["binding"]] == [13, 15]
assert [v[1] for v in rows[scores[0][1]]["binding"]] == [0, 9]
colors = [
    "#e5f2ee",
    "#c4e3dd",
    "#98cfc9",
    "#63b6b3",
    "#349797",
    "#17777e",
    "#155966",
    "#123d51",
]
ink = "#122f42"
muted = "#486576"
svg = [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 946" width="1120" height="946" role="img" aria-labelledby="t d">',
    '<title id="t">Program similarity in the saved control fit</title>',
    '<desc id="d">Cosine similarity of each pair among 19 retained programs. The largest value belongs to programs 13 and 15. Hover for exact values.</desc>',
    "<style>text { font-family: Helvetica,Arial,sans-serif; font-variant-numeric:tabular-nums } g:hover rect {stroke:#dd592d;stroke-width:3}</style>",
    '<rect width="1120" height="946" fill="#fafbf8"/>',
]


def text(x, y, t, size=16, color=ink, w=400, anchor="start"):
    svg.append(
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{w}" text-anchor="{anchor}">{t}</text>'
    )


def rect(x, y, a, b, c, r=0):
    svg.append(f'<rect x="{x}" y="{y}" width="{a}" height="{b}" fill="{c}" rx="{r}"/>')


text(42, 40, "BAMI    /    CONTROL FIT", 14, "#006c6c", 700)
text(1078, 40, "VIPER    /    BITWISE VERIFIED", 14, muted, 700, "end")
text(40, 92, "Similarity between retained programs", 40, ink, 700)
text(
    42,
    128,
    "19 programs    ·    2,000 ordered genes    ·    171 distinct comparisons",
    19,
    muted,
)
rect(41, 152, 1038, 1, "#b7ccce")
text(43, 187, "PROGRAM ID", 13, muted, 700)
text(238, 227, "Programs 13 and 15 are the closest pair.", 22, ink, 700)
text(238, 254, "Each square shows one measured cosine score.", 16, muted)
text(238, 277, "Darker shades indicate greater similarity.", 16, muted)
for i in range(1, 19):
    text(65, 212 + (i - 1) * 35, str(axis[i]), 16, ink, 600, "end")
for j in range(18):
    text(99 + j * 35, 859, str(axis[j]), 16, ink, 600, "middle")
for value, n in scores:
    a, b = rows[n]["binding"]
    x, y = 83 + a[2] * 35, 190 + (b[2] - 1) * 35
    shade = colors[max(0, min(7, int((value - 0.4) * 16)))]
    svg.append(
        f'<g data-ordinal="{n}"><title>Programs {a[1]} and {b[1]} · {value} · observation {n}</title>'
    )
    rect(x, y, 32, 32, shade, 4)
    if n == scores[-1][1]:
        svg.append(
            f'<rect x="{x}" y="{y}" width="32" height="32" rx="4" fill="none" stroke="#ed663d" stroke-width="3"/>'
        )
    svg.append("</g>")
rect(750, 186, 1, 660, "#cddbdd")
text(789, 210, "COSINE SIMILARITY", 14, muted, 700)
for i, c in enumerate(colors):
    rect(789 + i * 36, 230, 36, 20, c)
for i, t in enumerate(["0.40", "0.65", "0.90"]):
    text(789 + i * 144, 273, t, 15, muted, 400, ("start", "middle", "end")[i])
text(789, 353, "Highest scores", 22, ink, 700)
for j, (value, n) in enumerate(reversed(scores[-5:])):
    a, b = rows[n]["binding"]
    y = 396 + j * 45
    rect(789, y + 13, 287, 1, "#dae5e2")
    if j == 0:
        rect(789, y - 15, 6, 17, "#ed663d", 2)
    text(808, y, f"{a[1]}   /   {b[1]}", 18, ink, 700 if j == 0 else 400)
    text(1075, y, f"{value:.6f}", 18, ink, 700 if j == 0 else 400, "end")
text(789, 662, "Median", 17, muted)
text(1075, 662, f"{scores[85][0]:.6f}", 18, ink, 600, "end")
text(789, 703, "Lowest    ·    0 / 9", 17, muted)
text(1075, 703, f"{scores[0][0]:.6f}", 18, ink, 600, "end")
text(789, 777, "Both workers returned identical", 16, muted)
text(789, 800, "binary64 scores for every pair.", 16, muted)
rect(41, 887, 1038, 1, "#b7ccce")
text(42, 920, "Diagnostic run   " + run, 14, muted)
text(1078, 920, "Saved fit   " + record["plan"]["source"]["run"], 14, muted, 400, "end")
svg.append("</svg>")
out = Path("centers.svg")
out.write_text("\n".join(svg) + "\n")
assert len(ET.parse(out).findall("{*}g")) == 171
