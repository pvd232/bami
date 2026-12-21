"""Evaluate the four paired restart splits, full-bank swaps and Dixit matches."""

import gzip
import json
import subprocess
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
from typing import TypedDict

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import linear_sum_assignment
from viper import artifact
from viper.authoring import input, stage
from viper.config import DiagnosticConfig
from viper.outputs import output
from viper.roles import DataRole
from viper.stages import StageContext, diagnostic

from bami.data.control_consensus import THRESHOLD, VERIFIERS
from bami.diagnostics.cnmf_dixit_grade import (
    REFERENCES,
    gene_axis,
    measured_mean,
    rank_correlations,
    read_reference,
)
from bami.diagnostics.cnmf_filter_scores import cosine_endpoint_mean, summarize
from bami.diagnostics.consensus_matching import (
    enclosure_matrix,
    integer_rows,
    verify_assignment,
)
from bami.diagnostics.control_preprocessing import (
    mean_cluster_coverage,
    positive_separation_rate,
    retained_cluster_count,
)
from bami.diagnostics.portable_reference import units
from bami.diagnostics.restart_similarity import Interval
from experiments.cnmf04.banks import launch
from experiments.cnmf04.consensus import ARMS, POLICIES, SPLITS, partitions


class ReplayEntry(TypedDict):
    key: list[int]
    gap: list[str]
    sign: int | None


class ReplayScores(TypedDict):
    counts: list[int]
    retained: list[int]
    consistency: list[list[str] | None]
    entries: list[ReplayEntry]


def replay(
    programs: NDArray[np.float32],
    density: list[Interval],
    labels: list[NDArray[np.int32]],
    cutoff: Fraction,
) -> tuple[list[ReplayScores], dict[str, str]]:
    """Compute exact cross-restart cosine inventories in the existing Lean executable."""
    packet = json.dumps(
        [
            programs.view("<u4").reshape(360, programs.shape[2]).tolist(),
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
                        [0, 1],
                        [cutoff.numerator, cutoff.denominator],
                        [THRESHOLD.numerator, THRESHOLD.denominator],
                    ],
                    [
                        np.where(x.reshape(-1) < 0, 30, x.reshape(-1)).tolist()
                        for x in labels
                    ],
                ],
            ],
        ],
        separators=(",", ":"),
    ).encode()
    checker = VERIFIERS / "cnmfRepresentationScores"
    command = [str(checker)]
    result = subprocess.run(command, input=packet, stdout=subprocess.PIPE, check=True)
    return json.loads(result.stdout), {
        "checker_sha256": sha256(checker.read_bytes()).hexdigest(),
        "input_sha256": sha256(packet).hexdigest(),
        "output_sha256": sha256(result.stdout).hexdigest(),
    }


def score_coverage(
    context: StageContext[DiagnosticConfig],
    scores: ReplayScores,
    labels: NDArray[np.int32],
) -> dict[str, object]:
    """Independently check membership inventory and certify scalar endpoints."""
    memberships = [[bool(np.any(labels[r] == a)) for r in range(12)] for a in range(30)]
    counts = [sum(row) for row in memberships]
    retained = [a for a, count in enumerate(counts) if 10 * count >= 84]
    expected = [
        [a, b, r, s]
        for a, b in combinations(range(30), 2)
        for r, s in combinations(range(12), 2)
        if memberships[a][r]
        and memberships[a][s]
        and memberships[b][r]
        and memberships[b][s]
    ]
    if (
        scores["counts"] != counts
        or scores["retained"] != retained
        or [entry["key"] for entry in scores["entries"]] != expected
    ):
        raise ValueError("Lean comparison inventory disagrees with cluster membership")
    report: dict[str, object] = {}
    retained_result = context.evaluate(
        retained_cluster_count,
        Fraction(30),
        Fraction(30 - len(retained)),
        require_certified=True,
    )
    for name, chosen_ids in (("all", list(range(30))), ("covered", retained)):
        chosen = set(chosen_ids)
        entries = [
            e
            for e in scores["entries"]
            if e["key"][0] in chosen and e["key"][1] in chosen
        ]
        gaps = [Interval(Fraction(e["gap"][0]), Fraction(e["gap"][1])) for e in entries]
        signs = [gap.sign() for gap in gaps]
        if [e["sign"] for e in entries] != signs:
            raise ValueError("Unresolved or inconsistent separation sign")
        consistency = [scores["consistency"][i] for i in chosen_ids]
        coverage = (
            context.evaluate(
                mean_cluster_coverage,
                Fraction(sum(counts[i] for i in chosen_ids)),
                Fraction(len(chosen_ids)),
                Fraction(12),
                require_certified=True,
            )
            if chosen_ids
            else None
        )
        rate = (
            context.evaluate(
                positive_separation_rate,
                Fraction(signs.count(1)),
                Fraction(len(signs)),
                require_certified=True,
            )
            if signs
            else None
        )
        report[name] = {
            "clusters": len(chosen_ids),
            "retained_count_ref": retained_result.ref.digest,
            "mean_coverage": float(coverage.exact("value"))
            if coverage is not None
            else None,
            "coverage_ref": coverage.ref.digest if coverage is not None else None,
            "separation": summarize(context, gaps) if gaps else None,
            "consistency": (
                summarize(
                    context,
                    [Interval(*map(Fraction, v)) for v in consistency if v is not None],
                )
                if consistency and all(v is not None for v in consistency)
                else None
            ),
            "positive_rate": float(rate.exact("value")) if rate is not None else None,
            "positive_rate_ref": rate.ref.digest if rate is not None else None,
            "positive": signs.count(1),
            "negative": signs.count(-1),
            "ties": signs.count(0),
        }
    return report


def signed_rank_surrogate(
    centers: NDArray[np.float32], *, negative_weight: int = 1
) -> NDArray[np.float32]:
    r"""Preserve the exact rankings of signed H+ - H- coordinates without rounding.

    For a fitted negative-channel multiplier w, compare w H+ - H- exactly.
    Each binary32 word is decoded in units of 2^-149. Exact integer subtraction
    determines the ranks; replace each distinct value with its ordinal. The
    resulting small binary32 integers preserve all orderings and ties, hence
    the Spearman endpoint on the original ordered gene axis.
    """
    if negative_weight < 1:
        raise ValueError("Negative channel weight must be a positive integer")
    if centers.ndim != 2 or centers.shape[1] % 2 or centers.dtype.str != "<f4":
        raise ValueError("Expected paired positive and negative binary32 channels")
    rows = np.ascontiguousarray(centers).view("<u4")
    width = rows.shape[1] // 2
    ranked = np.empty((len(rows), width), dtype=np.float32)
    for i, row in enumerate(rows):
        projected = [
            negative_weight * units(int(a)) - units(int(b))
            for a, b in zip(row[:width], row[width:], strict=True)
        ]
        order = {value: rank for rank, value in enumerate(sorted(set(projected)))}
        ranked[i] = [order[value] for value in projected]
    return ranked


def external_score(
    context: StageContext[DiagnosticConfig],
    centers: NDArray[np.float32],
    genes: tuple[str, ...],
    covered: list[int],
    references,
) -> dict[str, object]:
    """Use the same positive one-to-one correspondence, with an actual shared axis."""
    report: dict[str, object] = {}
    for name, ref in references.items():
        lookup = {gene: i for i, gene in enumerate(ref.genes)}
        coordinates = [
            (i, lookup[gene])
            for i, gene in enumerate(genes)
            if all(gene in r.genes for r in references.values())
        ]
        if len(coordinates) < 2:
            raise ValueError("Insufficient shared genes")
        left, right = zip(*coordinates, strict=True)
        comparisons: dict[str, object] = {}
        for signature, state_matrix in (
            ("mean_z_difference", ref.mean_z_difference),
            ("welch_t", ref.welch_t),
        ):
            bounds = rank_correlations(centers[:, left], state_matrix[:, right])
            populations: dict[str, object] = {}
            for population, ids in (
                ("all", list(range(len(centers)))),
                ("covered", covered),
            ):
                if not ids:
                    populations[population] = None
                    continue
                weights = [
                    [
                        Interval(max(Fraction(), v.lower), max(Fraction(), v.upper))
                        for v in bounds[i]
                    ]
                    for i in ids
                ]
                rows, cols = linear_sum_assignment(
                    np.asarray([[float(v.lower) for v in row] for row in weights]),
                    maximize=True,
                )
                pairs = [(int(i), int(j)) for i, j in zip(rows, cols, strict=True)]
                verify_assignment(weights, pairs)
                score = measured_mean(
                    context, [weights[i][j] for i, j in pairs], len(ref.states)
                )
                populations[population] = {
                    "reference_one_to_one": score,
                    "pairs": [[ids[i], ref.states[j]] for i, j in pairs],
                    "programs": ids,
                    "states": list(ref.states),
                    "matrix": [
                        [[str(v.lower), str(v.upper)] for v in bounds[i]] for i in ids
                    ],
                }
            comparisons[signature] = populations
        report[name] = {"shared_genes": len(coordinates), "signatures": comparisons}
    return report


def recovery(context, bank, policy):
    """Match half-bank centers one-to-one and give unmatched centers zero credit."""
    splits = {}
    for split in SPLITS:
        sides = []
        for side in ("L", "R"):
            prefix = f"s{split}{side}_{policy}_"
            labels = bank[prefix + "labels"]
            counts = (labels[:, :, None] == np.arange(30)).any(axis=1).sum(axis=0)
            if not np.array_equal(counts, bank[prefix + "counts"]):
                raise ValueError("Half-bank coverage differs")
            sides.append(
                (
                    np.flatnonzero(counts >= 5),
                    list(integer_rows(bank[prefix + "centers"])),
                )
            )
        (left, x), (right, y) = sides
        grid = enclosure_matrix(x, y)
        detail = {}
        for name, li, ri in (
            ("all", np.arange(30), np.arange(30)),
            ("covered", left, right),
        ):
            if not len(li) or not len(ri):
                raise ValueError("Empty retained half")
            bounds = [[grid[i][j] for j in ri] for i in li]
            rows, cols = linear_sum_assignment(
                np.asarray([[float(v.lower) for v in row] for row in bounds]),
                maximize=True,
            )
            pairs = list(zip(rows.tolist(), cols.tolist(), strict=True))
            verify_assignment(bounds, pairs)
            scores = [bounds[i][j] for i, j in pairs]
            detail[name] = {
                "left": li.tolist(),
                "right": ri.tolist(),
                "pairs": [[int(li[i]), int(ri[j])] for i, j in pairs],
                "score": measured_mean(context, scores, max(len(li), len(ri))),
            }
        splits[split] = detail
    result = {"splits": splits}
    for name in ("all", "covered"):
        endpoints = [d[name]["score"] for d in splits.values()]
        intervals = [
            Interval(Fraction(s["lower"]), Fraction(s["upper"])) for s in endpoints
        ]
        result[name] = measured_mean(context, intervals, len(SPLITS))
    return result


def check_rounding(data):
    """Require both endpoints of every reported mean to round to one binary64 word."""
    if isinstance(data, dict):
        if "lower" in data and "upper" in data:
            interval = Interval(Fraction(data["lower"]), Fraction(data["upper"]))
            data["bits"] = interval.word()
        else:
            for child in data.values():
                check_rounding(child)
    elif isinstance(data, list):
        for child in data:
            check_rounding(child)


@diagnostic(config=DiagnosticConfig)
def compare(context: StageContext[DiagnosticConfig]) -> None:
    """Check common axes, save swap witnesses and measure all nine conditions."""
    refs = {k: read_reference(context, k, v["sha256"]) for k, v in REFERENCES.items()}
    report = {}
    with (
        context.outputs["evidence"].open("wb") as raw,
        gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, compresslevel=1) as stream,
    ):
        for arm in ARMS:
            with (
                context.input_file(arm).open() as f,
                np.load(f, allow_pickle=False) as bank,
            ):
                if str(bank["arm"]) != arm:
                    raise ValueError("Incorrect consensus treatment")
                if arm == ARMS[0]:
                    genes, cells = gene_axis(bank["gene_ids"]), bank["cell_ids"]
                if genes != gene_axis(bank["gene_ids"]) or not np.array_equal(
                    cells, bank["cell_ids"]
                ):
                    raise ValueError("Training axes differ")
                for key, ids in partitions():
                    if not np.array_equal(bank[key + "_restarts"], ids):
                        raise ValueError("Unexpected restart split")
                density = [
                    Interval(Fraction(str(a)), Fraction(str(b)))
                    for a, b in bank["full_bounds"]
                ]
                labels = [bank[f"full_{p}_labels"] for p in POLICIES]
                swaps, receipt = replay(
                    bank["programs"], density, labels, Fraction(str(bank["cutoff"]))
                )
                stream.write(
                    (json.dumps([arm, swaps], separators=(",", ":")) + "\n").encode()
                )
                report[arm] = {
                    "candidate_sha256": str(bank["candidate_sha256"]),
                    "replay": receipt,
                }
                for policy, label, scores in zip(POLICIES, labels, swaps, strict=True):
                    centers = bank[f"full_{policy}_centers"]
                    if arm != "poisson_clip":
                        centers = signed_rank_surrogate(
                            centers, negative_weight=2 if arm == "linear_double" else 1
                        )
                    row = {
                        "kept": int((label >= 0).sum()),
                        "coverage": score_coverage(context, scores, label),
                        "stability": recovery(context, bank, policy),
                        "external": external_score(
                            context, centers, genes, scores["retained"], refs
                        ),
                    }
                    check_rounding(row)
                    report[arm][policy] = row
                    print(
                        arm,
                        policy,
                        "verified",
                        row["stability"]["covered"]["value"],
                        flush=True,
                    )
    context.outputs["results"].write_text(
        json.dumps(report, allow_nan=False, separators=(",", ":"))
    )


def run(consensus):
    sources = {arm: artifact(consensus, "fits", stage="screen_" + arm) for arm in ARMS}
    for key, ref in REFERENCES.items():
        sources[key] = artifact(
            ref["uri"], "state_signatures", stage="reconstruct_dixit_gene_states"
        )
    bindings = tuple(
        input(key, source=ref, path=f"inputs/{key}.npz") for key, ref in sources.items()
    )
    comparison = stage(
        compare,
        stage_id="compare",
        config=DiagnosticConfig(),
        inputs=bindings,
        outputs={
            "results": output(
                relative_path="results.json", data_role=DataRole.BENCHMARK
            ),
            "evidence": output(
                relative_path="swaps.jsonl.gz", data_role=DataRole.BENCHMARK
            ),
        },
        computations=(
            cosine_endpoint_mean,
            positive_separation_rate,
            mean_cluster_coverage,
            retained_cluster_count,
        ),
        file_access="unrestricted",
        reuse="never",
    )
    return launch("cnmf04_scores", [comparison], comparison.outputs["results"])
