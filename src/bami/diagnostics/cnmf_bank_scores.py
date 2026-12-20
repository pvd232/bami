"""Shared CNMF bank scoring, independent of the representation or treatment."""

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from itertools import combinations
from pathlib import Path
from typing import Literal, TypedDict

import numpy as np
import torch
from numpy.typing import NDArray
from scipy.optimize import linear_sum_assignment
from sklearn.cluster import kmeans_plusplus
from viper.config import BuildConfig, DiagnosticConfig
from viper.stages import StageContext, build, diagnostic

from bami.data.cnmf_background import signed_feature_axis
from bami.diagnostics.candidate_density import (
    CandidateDensity,
    density_scores,
    retain_density,
)
from bami.diagnostics.cnmf_dixit_grade import (
    REFERENCES,
    gene_axis,
    measured_mean,
    rank_correlations,
    read_reference,
)
from bami.diagnostics.cnmf_filter_scores import summarize
from bami.diagnostics.consensus_matching import verify_assignment
from bami.diagnostics.control_preprocessing import (
    mean_cluster_coverage,
    positive_separation_rate,
    retained_cluster_count,
)
from bami.diagnostics.exact_kmeans import certify_kmeans, exact_kmeans
from bami.diagnostics.portable_reference import units
from bami.diagnostics.restart_similarity import Interval

type Policy = Literal["unfiltered", "primary"]
POLICIES: tuple[Policy, ...] = ("unfiltered", "primary")
THRESHOLD = Fraction("0.7214")
VERIFIERS = Path(__file__).resolve().parents[3] / "lean/.lake/build/bin"


class ReplayEntry(TypedDict):
    key: list[int]
    gap: list[str]
    sign: int | None


class ReplayScores(TypedDict):
    counts: list[int]
    retained: list[int]
    consistency: list[list[str] | None]
    entries: list[ReplayEntry]


class BankConfig(BuildConfig):
    """Authenticate the upstream bank and use the frozen consensus policy."""

    candidate_sha256: str
    source_run: str
    source_stage: str = "fit_representation"


@dataclass(frozen=True)
class Clustering:
    """The winning exact clustering plus the full initialization inventory."""

    labels: NDArray[np.int32]
    centers: NDArray[np.float32]
    counts: NDArray[np.int64]
    start_labels: NDArray[np.int32]
    start_centers: NDArray[np.float32]
    starts: NDArray[np.int32]
    inertias: tuple[int, ...]
    iterations: tuple[int, ...]


def cluster(
    programs: NDArray[np.float32],
    density: tuple[CandidateDensity, ...],
    policy: Policy,
    seed: int,
) -> Clustering:
    """Fit ten checked Lloyd initializations to one density-surviving inventory."""
    r, k, p = programs.shape
    selected = np.asarray(
        [
            i
            for i, row in enumerate(density)
            if policy == "unfiltered" or retain_density(row.density, THRESHOLD)
        ],
        dtype=np.int32,
    )
    if len(selected) < k:
        raise ValueError(f"{policy}: fewer candidates than clusters")
    candidates = np.ascontiguousarray(programs.reshape(r * k, p)[selected])
    device = torch.from_numpy(candidates).to("cuda")
    rng = np.random.RandomState(seed)
    starts: list[NDArray[np.int32]] = []
    labels: list[NDArray[np.int32]] = []
    centers: list[NDArray[np.float32]] = []
    inertias: list[int] = []
    iterations: list[int] = []
    for start in range(10):
        initial, positions = kmeans_plusplus(candidates, n_clusters=k, random_state=rng)
        result = exact_kmeans(
            device, torch.from_numpy(initial).to("cuda"), max_iterations=300
        )
        inertia = certify_kmeans(device, result, verifier=VERIFIERS / "exactKMeans")
        starts.append(selected[positions])
        labels.append(result.labels.cpu().numpy().astype(np.int32))
        centers.append(result.centers.cpu().numpy())
        inertias.append(inertia)
        iterations.append(result.iterations)
        print(f"{policy}: {start + 1}/10 verified initializations", flush=True)
    best = min(range(10), key=inertias.__getitem__)
    assignments = np.full(r * k, -1, dtype=np.int32)
    assignments[selected] = labels[best]
    assignments = assignments.reshape(r, k)
    counts = (assignments[:, :, None] == np.arange(k)).any(axis=1).sum(axis=0)
    if np.any(counts <= 0):
        raise ValueError("Empty consensus cluster")
    return Clustering(
        assignments,
        centers[best],
        counts,
        np.stack(labels),
        np.stack(centers),
        np.stack(starts),
        tuple(inertias),
        tuple(iterations),
    )


@build(config=BankConfig)
def fit_shared_consensus(context: StageContext[BankConfig]) -> None:
    """Cluster an authenticated original or explicitly ordered signed-channel bank."""
    raw = context.input_file("candidates").read_bytes()
    if sha256(raw).hexdigest() != context.config.candidate_sha256:
        raise ValueError("Candidate bank digest mismatch")
    with np.load(BytesIO(raw), allow_pickle=False) as archive:
        programs = archive["programs"]
        genes = archive["gene_ids"]
        seed = int(archive["seed"].item())
        arm = str(archive["arm"].item())
        signed = "feature_ids" in archive.files
        features = archive["feature_ids"] if signed else genes
    expected_features = signed_feature_axis(genes) if signed else genes
    if (
        programs.shape != (12, 30, len(expected_features))
        or not np.array_equal(features, expected_features)
        or programs.dtype.str != "<f4"
        or not np.isfinite(programs).all()
        or np.any(programs < 0)
        or len(gene_axis(genes)) != 2000
    ):
        raise ValueError("Invalid candidate inventory")
    density = density_scores(
        programs, 3, device="cuda", verifier=VERIFIERS / "candidateDensity"
    )
    payload: dict[str, object] = {
        "candidate_sha256": np.asarray(context.config.candidate_sha256),
        "source_run": np.asarray(context.config.source_run),
        "source_stage": np.asarray(context.config.source_stage),
        "arm": np.asarray(arm),
        "gene_ids": genes,
        "seed": np.asarray(seed),
        "density_bounds": np.asarray(
            [[str(row.density.lower), str(row.density.upper)] for row in density]
        ),
        "neighbors": json.dumps(
            [
                [
                    [neighbor.index, str(neighbor.squared_units)]
                    for neighbor in row.neighbors
                ]
                for row in density
            ],
            separators=(",", ":"),
        ),
        "density_checker_sha256": sha256(
            (VERIFIERS / "candidateDensity").read_bytes()
        ).hexdigest(),
        "kmeans_checker_sha256": sha256(
            (VERIFIERS / "exactKMeans").read_bytes()
        ).hexdigest(),
    }
    if signed:
        payload["feature_ids"] = features
    for policy in POLICIES:
        fit = cluster(programs, density, policy, seed)
        payload.update(
            {
                f"{policy}_labels": fit.labels,
                f"{policy}_centers": fit.centers,
                f"{policy}_counts": fit.counts,
                f"{policy}_start_labels": fit.start_labels,
                f"{policy}_start_centers": fit.start_centers,
                f"{policy}_starts": fit.starts,
                f"{policy}_inertias": np.asarray([str(i) for i in fit.inertias]),
                f"{policy}_iterations": np.asarray(fit.iterations),
            }
        )
    with context.outputs["consensus"].open("wb") as stream:
        np.savez(
            stream,
            allow_pickle=False,
            **{key: np.asarray(value) for key, value in payload.items()},
        )


def replay(
    programs: NDArray[np.float32],
    density: list[Interval],
    labels: list[NDArray[np.int32]],
    *,
    signed: bool = False,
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
                    [[0, 1], [THRESHOLD.numerator, THRESHOLD.denominator]],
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
    command = [str(checker), "signed"] if signed else [str(checker)]
    result = subprocess.run(command, input=packet, stdout=subprocess.PIPE, check=True)
    return json.loads(result.stdout), {
        "checker_sha256": sha256(checker.read_bytes()).hexdigest(),
        "input_sha256": sha256(packet).hexdigest(),
        "output_sha256": sha256(result.stdout).hexdigest(),
    }


type ReplayResult = tuple[list[ReplayScores], dict[str, str]]


def replay_modes(
    programs: NDArray[np.float32],
    density: list[Interval],
    labels: list[NDArray[np.int32]],
    *,
    signed: bool,
) -> tuple[ReplayResult, ReplayResult | None]:
    """Replay the identical native and projected inventories concurrently.

    Each executable receives the original authenticated coordinates and mask.
    Only independent subprocess scheduling changes; result ordering, checker
    identities, and replay receipts remain the same.
    """
    if not signed:
        return replay(programs, density, labels), None
    with ThreadPoolExecutor(max_workers=2) as pool:
        native = pool.submit(replay, programs, density, labels)
        projected = pool.submit(replay, programs, density, labels, signed=True)
        return native.result(), projected.result()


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
            "mean_coverage": float(coverage.value) if coverage is not None else None,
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
            "positive_rate": float(rate.value) if rate is not None else None,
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
) -> dict[str, object]:
    """Use the same positive one-to-one correspondence, with an actual shared axis."""
    report: dict[str, object] = {}
    for name, source in REFERENCES.items():
        ref = read_reference(context, name, source["sha256"])
        lookup = {gene: i for i, gene in enumerate(ref.genes)}
        coordinates = [
            (i, lookup[gene]) for i, gene in enumerate(genes) if gene in lookup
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


@diagnostic(config=DiagnosticConfig)
def score_shared_bank(context: StageContext[DiagnosticConfig]) -> None:
    """Score the same candidate and consensus inventory using shared certified metrics."""
    raw = context.input_file("candidates").read_bytes()
    fit_raw = context.input_file("consensus").read_bytes()
    with (
        np.load(BytesIO(raw), allow_pickle=False) as a,
        np.load(BytesIO(fit_raw), allow_pickle=False) as fit,
    ):
        digest = sha256(raw).hexdigest()
        if str(fit["candidate_sha256"].item()) != digest:
            raise ValueError("Consensus and candidates differ")
        programs = a["programs"]
        genes = gene_axis(a["gene_ids"])
        if not np.array_equal(a["gene_ids"], fit["gene_ids"]):
            raise ValueError("Consensus gene axis differs")
        signed = "feature_ids" in a.files
        weighted = (
            "treatment" in a.files and str(a["treatment"].item()) == "linear_double"
        )
        if signed and (
            "feature_ids" not in fit.files
            or not np.array_equal(a["feature_ids"], signed_feature_axis(a["gene_ids"]))
            or not np.array_equal(a["feature_ids"], fit["feature_ids"])
        ):
            raise ValueError("Consensus channel axis differs")
        density = [
            Interval(Fraction(lo), Fraction(hi)) for lo, hi in fit["density_bounds"]
        ]
        labels = [fit[f"{policy}_labels"] for policy in POLICIES]
        centers = [fit[f"{policy}_centers"] for policy in POLICIES]
        source_run = str(fit["source_run"].item())
        arm = str(fit["arm"].item())

    # The exact-state replay computes every eligible cross-restart cosine from
    # original binary32 coordinates. Python separately checks the full inventory.
    print("Starting exact Lean restart-score replay.", flush=True)
    (results, receipt), projection = replay_modes(
        programs, density, labels, signed=signed
    )
    projected, projected_receipt = (
        projection if projection is not None else (None, None)
    )
    report: dict[str, object] = {}
    for i, (policy, scores, assignments, center) in enumerate(
        zip(POLICIES, results, labels, centers, strict=True)
    ):
        internal = score_coverage(context, scores, assignments)
        external_center = (
            signed_rank_surrogate(center, negative_weight=2 if weighted else 1)
            if signed
            else center
        )
        external = external_score(context, external_center, genes, scores["retained"])
        endpoints = {"internal": internal, "external": external}
        if weighted:
            endpoints["external_weighted"] = external_score(
                context, signed_rank_surrogate(center), genes, scores["retained"]
            )
        if projected is not None:
            endpoints["signed_internal"] = score_coverage(
                context, projected[i], assignments
            )
        report[policy] = endpoints
        print(f"{arm}/{policy}: certified internal and Dixit endpoints.", flush=True)

    context.outputs["scores"].write_text(
        json.dumps(
            {
                "arm": arm,
                "source_run": source_run,
                "candidate_sha256": digest,
                "consensus_sha256": sha256(fit_raw).hexdigest(),
                "replay": receipt,
                "inventory": results,
                "signed_inventory": projected,
                "signed_replay": projected_receipt,
                "report": report,
            },
            separators=(",", ":"),
        )
    )
