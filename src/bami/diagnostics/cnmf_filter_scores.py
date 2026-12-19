"""CNMF-01: compare all eligible true cosine swaps on frozen assignments."""

import json
import subprocess
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from itertools import combinations
from pathlib import Path

import numpy as np
from viper.config import DiagnosticConfig
from viper.metrics import metric
from viper.stages import StageContext, diagnostic

from bami.diagnostics.candidate_density import retain_density
from bami.diagnostics.cnmf_density import CANDIDATE_SHA256
from bami.diagnostics.cnmf_filter_consensus import CALIBRATION_SHA256, CONDITIONS
from bami.diagnostics.control_preprocessing import positive_separation_rate
from bami.diagnostics.restart_similarity import Interval, group_similarity, mean
from bami.proofs import Recovery

RUN = "01MA7C4SK9ZRTDME63734EZJJJ"
FIT_DIGESTS = {
    "unfiltered": "8f7681285d42852b86b4a8d708729e1dc9be938f0a7178fa3dca2a207c9700b5",
    "primary": "744dcac6a835619c977963cbc8e6a1e0056358f2c67f8f3a784f58d4ddbddd36",
    "aggressive": "381c495cf14768d839552ea1615dfd4a47c5aefdce2db0265d84a53341f3e0a7",
    "conservative": "a3984fb207d2d6d60b1c5c6d1e96867412c5412e38b2524e818841e194ed8ef2",
}


@metric(specification=Recovery.average)
def cosine_endpoint_mean(score_sum: Fraction, partitions: Fraction) -> Fraction:
    """Mean rational enclosure endpoint: sum of scores / eligible population size."""
    return score_sum / partitions


def require_bytes(
    context: StageContext[DiagnosticConfig], key: str, digest: str
) -> bytes:
    """Authenticate the full serialized artifact before decoding any fields."""
    with context.input_file(key).open() as stream:
        raw = stream.read()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"Unexpected {key} identity")
    return raw


def bounds_of(v: Interval) -> list[str]:
    return [str(v.lower), str(v.upper)]


def summarize(
    context: StageContext[DiagnosticConfig], scores: list[Interval]
) -> dict[str, object]:
    """Certify equal weighting of the supplied, independently replayed endpoints."""
    if not scores:
        raise ValueError("Undefined required population")
    n = Fraction(len(scores))
    lo = context.evaluate(
        cosine_endpoint_mean,
        sum((s.lower for s in scores), Fraction()),
        n,
        require_certified=True,
    )
    hi = context.evaluate(
        cosine_endpoint_mean,
        sum((s.upper for s in scores), Fraction()),
        n,
        require_certified=True,
    )
    v = Interval(lo.exact("value"), hi.exact("value"))
    if v != mean(scores):
        raise ValueError("Endpoint mean differs")
    return {
        "count": len(scores),
        "lower": str(v.lower),
        "upper": str(v.upper),
        "value": float(v.lower),
        "lower_ref": lo.ref.digest,
        "upper_ref": hi.ref.digest,
    }


@diagnostic(config=DiagnosticConfig)
def compare_filters(context: StageContext[DiagnosticConfig]) -> None:
    """Preserve every eligible tuple and certify both mask-conditioned populations."""
    with np.load(
        BytesIO(require_bytes(context, "candidates", CANDIDATE_SHA256)),
        allow_pickle=False,
    ) as a:
        h = a["programs"]
        genes = a["gene_ids"]
    if (
        h.shape != (12, 30, 2000)
        or h.dtype.str != "<f4"
        or not np.isfinite(h).all()
        or np.any(h < 0)
    ):
        raise ValueError("Invalid candidate matrix")
    calibration = json.loads(require_bytes(context, "calibration", CALIBRATION_SHA256))
    rows = calibration["candidates"]
    if [r["candidate"] for r in rows] != list(range(360)):
        raise ValueError("Invalid density inventory")
    density = [Interval(Fraction(r["lower"]), Fraction(r["upper"])) for r in rows]
    thresholds = {
        "unfiltered": Fraction(0),
        "primary": Fraction("0.7214"),
        "aggressive": Fraction("0.6421"),
        "conservative": Fraction("0.7833"),
    }
    labels = []
    for condition in CONDITIONS:
        with np.load(
            BytesIO(require_bytes(context, condition, FIT_DIGESTS[condition])),
            allow_pickle=False,
        ) as a:
            lab = a["labels"]
            if not np.array_equal(a["gene_ids"], genes) or lab.shape != (12, 30):
                raise ValueError("Clustering axis mismatch")
            if np.any(lab < -1) or np.any(lab >= 30):
                raise ValueError("Invalid label")
            observed = np.flatnonzero(lab.reshape(-1) >= 0)
            expected = [
                i
                for i, d in enumerate(density)
                if condition == "unfiltered" or retain_density(d, thresholds[condition])
            ]
            if not np.array_equal(observed, expected) or not np.array_equal(
                observed, a["candidate_ids"]
            ):
                raise ValueError("Density mask disagreement")
            labels.append(lab)

    # Generate a single exact pair cache from original binary32 rows.
    group = group_similarity(row.tobytes() for row in h.reshape(360, 2000))
    native = []
    for condition, lab in zip(CONDITIONS, labels, strict=True):
        groups = [
            [tuple(map(int, r * 30 + np.flatnonzero(lab[r] == a))) for r in range(12)]
            for a in range(30)
        ]
        counts = [sum(bool(g) for g in cluster) for cluster in groups]
        retained = [a for a, n in enumerate(counts) if 10 * n >= 84]
        consistency = []
        for gs in groups:
            consistency.append(
                mean(group(x, y) for x, y in combinations([g for g in gs if g], 2))
            )
        entries = []
        for a, b in combinations(range(30), 2):
            for r, s in combinations(range(12), 2):
                ar, br, ass, bs = groups[a][r], groups[b][r], groups[a][s], groups[b][s]
                if ar and br and ass and bs:
                    gap = mean((group(ar, ass), group(br, bs))) - mean(
                        (group(ar, bs), group(br, ass))
                    )
                    entries.append(
                        {"key": [a, b, r, s], "gap": bounds_of(gap), "sign": gap.sign()}
                    )
        native.append(
            {
                "counts": counts,
                "retained": retained,
                "consistency": [bounds_of(v) for v in consistency],
                "entries": entries,
            }
        )
        print(
            f"{condition}: {len(entries)} exact comparisons across all clusters.",
            flush=True,
        )

    # Separate executable reads the original words and recomputes both masks and all scores.
    path = Path(__file__).resolve().parents[3] / "lean/.lake/build/bin/cnmfFilterScores"
    checker_sha = sha256(path.read_bytes()).hexdigest()
    # Lean's right-associated product (rows × bounds × thresholds × labels)
    # decodes two-element JSON products, rather than a flat four-element list.
    packet = json.dumps(
        [
            h.view("<u4").reshape(360, 2000).tolist(),
            [
                [
                    [
                        v.lower.numerator,
                        v.lower.denominator,
                        v.upper.numerator,
                        v.upper.denominator,
                    ]
                    for v in density
                ],
                [
                    [
                        [thresholds[c].numerator, thresholds[c].denominator]
                        for c in CONDITIONS
                    ],
                    [
                        np.where(a.reshape(-1) < 0, 30, a.reshape(-1)).tolist()
                        for a in labels
                    ],
                ],
            ],
        ],
        separators=(",", ":"),
    ).encode()
    print(
        "Starting independent Lean replay of all masks, eligible tuples, and exact cosine enclosures.",
        flush=True,
    )
    completed = subprocess.run(
        [str(path)], input=packet, stdout=subprocess.PIPE, check=True
    )
    verified = json.loads(completed.stdout)
    # Rational text from Lean may differ in formatting; canonicalize to Fraction.
    for proposal, replay in zip(native, verified, strict=True):
        for k in ("counts", "retained"):
            if proposal[k] != replay[k]:
                raise ValueError(f"Lean {k} mismatch")
        if [[Fraction(v) for v in row] for row in proposal["consistency"]] != [
            [Fraction(v) for v in row] for row in replay["consistency"]
        ]:
            raise ValueError("Lean consistency mismatch")
        for p, r in zip(proposal["entries"], replay["entries"], strict=True):
            if (
                p["key"] != r["key"]
                or p["sign"] != r["sign"]
                or list(map(Fraction, p["gap"])) != list(map(Fraction, r["gap"]))
            ):
                raise ValueError("Lean comparison mismatch")
    print("Independent replay passed; evaluating certified scalar means.", flush=True)
    report = {}
    for condition, scores in zip(CONDITIONS, native, strict=True):
        report[condition] = {}
        for policy in ("all", "covered"):
            ids = list(range(30)) if policy == "all" else scores["retained"]
            chosen = set(ids)
            eligible = [
                e
                for e in scores["entries"]
                if e["key"][0] in chosen and e["key"][1] in chosen
            ]
            gaps = [Interval(*map(Fraction, e["gap"])) for e in eligible]
            consistency = [
                Interval(*map(Fraction, scores["consistency"][i])) for i in ids
            ]
            positives = sum(e["sign"] > 0 for e in eligible)
            rate = context.evaluate(
                positive_separation_rate,
                Fraction(positives),
                Fraction(len(eligible)),
                require_certified=True,
            )
            report[condition][policy] = {
                "clusters": len(ids),
                "separation": summarize(context, gaps),
                "consistency": summarize(context, consistency),
                "positive": positives,
                "negative": sum(e["sign"] < 0 for e in eligible),
                "ties": sum(e["sign"] == 0 for e in eligible),
                "positive_rate": str(rate.exact("value")),
            }
    context.outputs["scores"].write_text(
        json.dumps(
            {
                "report": report,
                "checker_sha256": checker_sha,
                "checker_input_sha256": sha256(packet).hexdigest(),
                "checker_output_sha256": sha256(completed.stdout).hexdigest(),
                "inventory": native,
            },
            separators=(",", ":"),
        )
    )
