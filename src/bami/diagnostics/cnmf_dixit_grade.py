"""Grade frozen CNMF consensus banks against independent Dixit gene states."""

import json
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from typing import TypedDict

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import linear_sum_assignment
from scipy.stats import rankdata
from viper.config import DiagnosticConfig
from viper.stages import StageContext, diagnostic

from bami.diagnostics.cnmf_filter_scores import FIT_DIGESTS, cosine_endpoint_mean
from bami.diagnostics.consensus_matching import verify_assignment
from bami.diagnostics.restart_similarity import Interval, cosine

FIT_URI = "viper://pvd232/bami_fresh_20261214@9a870d1c632764d84001c444b95c10f3b36b90f1fd0247fba7a9c4d8663f2162/experiments/cnmf_filter_consensus_v3/runs/remove_intercept_clip/01MA7C4SK9ZRTDME63734EZJJJ/resolved.yaml"
REFERENCES = {
    "dixit_k562_coarse": {
        "run": "01MA7AFZMWRN2XCRRJFTGAY93B",
        "sha256": "4e1cc506cc949f9b4596f2a551340112c4e194d169a22650f22bdb53e6608a75",
        "uri": "viper://pvd232/bami_fresh_20261214@2a6ea50fb098f52766f2f0d18514eaad61ead3ebff91a6c52ed5a7cdfc69e06e/experiments/dixit_gene_level_validation/runs/reconstructed_wt/01MA7AFZMWRN2XCRRJFTGAY93B/resolved.yaml",
    },
    "dixit_k562_fine": {
        "run": "01MA7AD38XZQHRKPRT6W1XTSP1",
        "sha256": "eb8010259cdf63a597d397817cc2ee8c40671cd8202855066d1228121779a446",
        "uri": "viper://pvd232/bami_fresh_20261214@92f13948fdb1bd1ee058a1831257a04389f1a5cdd4e13bd12fa0765c03c21884/experiments/dixit_gene_level_validation/runs/reconstructed_wt/01MA7AD38XZQHRKPRT6W1XTSP1/resolved.yaml",
    },
}


type Array = NDArray[np.generic]
type Bounds = list[list[Interval]]
type Archive = dict[str, Array]


@dataclass(frozen=True)
class ConsensusBank:
    centers: Array
    genes: tuple[str, ...]
    covered: tuple[int, ...]


@dataclass(frozen=True)
class ReferenceBank:
    genes: tuple[str, ...]
    states: tuple[int, ...]
    mean_z_difference: Array
    welch_t: Array


class MeanEnclosure(TypedDict):
    lower: str
    upper: str
    value: float
    denominator: int
    lower_ref: str
    upper_ref: str


class ProgramGrade(TypedDict):
    reference_one_to_one: MeanEnclosure
    reference_best: MeanEnclosure
    program_best: MeanEnclosure
    symmetric_one_to_one: MeanEnclosure
    pairs: list[list[int]]
    program_ids: list[int]
    state_ids: list[int]
    matrix: list[list[list[str]]]


class SignatureGrades(TypedDict):
    mean_z_difference: ProgramGrade
    welch_t: ProgramGrade


class CoverageGrades(TypedDict):
    all: SignatureGrades
    covered: SignatureGrades


def read_archive(
    context: StageContext[DiagnosticConfig],
    name: str,
    expected: str,
) -> Archive:
    """Authenticate the serialized input before decoding its arrays."""
    with context.input_file(name).open() as stream:
        raw = stream.read()

    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"Artifact identity mismatch: {name}")

    with np.load(BytesIO(raw), allow_pickle=False) as archive:
        return {key: archive[key] for key in archive.files}


def gene_axis(values: Array) -> tuple[str, ...]:
    """Canonicalize ordered Ensembl IDs and reject duplicate identities."""
    if values.ndim != 1:
        raise ValueError("Expected a one-dimensional gene axis")

    genes = tuple(str(value).split(".")[0] for value in values)
    if len(set(genes)) != len(genes):
        raise ValueError("Duplicate canonical gene IDs")
    return genes


def read_consensus(
    context: StageContext[DiagnosticConfig],
    name: str,
    digest: str,
) -> ConsensusBank:
    """Validate a frozen 30-program bank and its distinct-restart coverage."""
    archive = read_archive(context, name, digest)
    centers = archive["centers"]
    genes = gene_axis(archive["gene_ids"])
    labels = archive["labels"]

    if centers.shape != (30, 2000) or len(genes) != 2000:
        raise ValueError("Unexpected consensus dimensions")
    if labels.shape != (12, 30) or labels.dtype.kind not in "iu":
        raise ValueError("Invalid restart/component inventory")
    label_ids = labels.astype(np.int64)
    if not np.array_equal(labels, label_ids) or np.any(
        (label_ids < -1) | (label_ids >= 30)
    ):
        raise ValueError("Invalid cluster assignment")

    counts = (label_ids[:, :, None] == np.arange(30)).any(axis=1).sum(axis=0)
    if not np.array_equal(counts, archive["restart_counts"]):
        raise ValueError("Coverage counts disagree")

    covered = tuple(int(i) for i in np.flatnonzero(10 * counts >= 84))
    return ConsensusBank(centers=centers, genes=genes, covered=covered)


def read_reference(
    context: StageContext[DiagnosticConfig],
    name: str,
    digest: str,
) -> ReferenceBank:
    """Validate the reference state and gene axes against both signatures."""
    archive = read_archive(context, name, digest)
    genes = gene_axis(archive["gene_ids"])
    state_axis = archive["states"]
    if state_axis.ndim != 1:
        raise ValueError("Invalid state axis")
    states = tuple(int(value) for value in state_axis)
    if not states or len(set(states)) != len(states):
        raise ValueError("Invalid reference state identities")

    mean_z = archive["mean_z_difference"]
    welch_t = archive["welch_t"]
    if mean_z.shape != (len(states), len(genes)) or welch_t.shape != mean_z.shape:
        raise ValueError("Reference signatures disagree with their axes")

    return ReferenceBank(
        genes=genes,
        states=states,
        mean_z_difference=mean_z,
        welch_t=welch_t,
    )


def align_gene_axes(
    bank: ConsensusBank,
    reference: ReferenceBank,
) -> tuple[NDArray[np.intp], NDArray[np.intp]]:
    """Match the historical bank's frozen common gene population."""
    lookup = {gene: index for index, gene in enumerate(reference.genes)}
    pairs = [
        (index, lookup[gene]) for index, gene in enumerate(bank.genes) if gene in lookup
    ]
    if len(pairs) != 1841:
        raise ValueError("Unexpected historical shared gene population")

    left, right = zip(*pairs, strict=True)
    return np.asarray(left, dtype=np.intp), np.asarray(right, dtype=np.intp)


def centered_rank_words(values: Array) -> NDArray[np.int64]:
    """Return exact centered doubled average ranks.

    For p genes, each coordinate is 2 * rank(x_j) - (p + 1).
    The common factor of two cancels in Spearman correlation.
    """
    if values.ndim != 2 or not np.isfinite(values).all():
        raise ValueError("Invalid rank population")

    doubled = 2 * rankdata(values, method="average", axis=1)
    integral = doubled.astype(np.int64)
    if not np.array_equal(doubled, integral):
        raise ArithmeticError("Rank grid violation")

    words = integral - (values.shape[1] + 1)
    if np.any(words.sum(axis=1) != 0) or np.any((words == 0).all(axis=1)):
        raise ValueError("Undefined centered rank vector")
    return words


def rank_correlations(x: Array, y: Array) -> Bounds:
    """Enclose signed Spearman correlations using exact int64 products."""
    a = centered_rank_words(x)
    b = centered_rank_words(y)
    p = a.shape[1]
    if b.shape[1] != p or p**3 >= 2**63:
        raise ValueError("Integer accumulation bound or gene axis mismatch")

    dots = a @ b.T
    left_norms = (a * a).sum(axis=1)
    right_norms = (b * b).sum(axis=1)

    return [
        [
            cosine(int(dots[i, j]), int(left_norms[i]) * int(right_norms[j]))
            for j in range(len(b))
        ]
        for i in range(len(a))
    ]


def measured_mean(
    context: StageContext[DiagnosticConfig],
    values: list[Interval],
    denominator: int,
) -> MeanEnclosure:
    """Certify mean endpoints; unmatched members contribute zero."""
    if denominator <= 0 or len(values) > denominator:
        raise ValueError("Invalid mean population")

    lower_result = context.evaluate(
        cosine_endpoint_mean,
        sum((value.lower for value in values), Fraction()),
        Fraction(denominator),
        require_certified=True,
    )
    upper_result = context.evaluate(
        cosine_endpoint_mean,
        sum((value.upper for value in values), Fraction()),
        Fraction(denominator),
        require_certified=True,
    )
    lower = lower_result.exact("value")
    upper = upper_result.exact("value")
    if lower is None or upper is None or lower > upper:
        raise ValueError("Missing or invalid certified enclosure")

    return {
        "lower": str(lower),
        "upper": str(upper),
        "value": float(lower),
        "denominator": denominator,
        "lower_ref": lower_result.ref.digest,
        "upper_ref": upper_result.ref.digest,
    }


def grade_programs(
    context: StageContext[DiagnosticConfig],
    bounds: Bounds,
    program_ids: tuple[int, ...],
    state_ids: tuple[int, ...],
) -> ProgramGrade:
    """Grade positive rank correspondence with certified mean endpoints."""
    if not program_ids or not state_ids:
        raise ValueError("Undefined correspondence population")
    if len(bounds) != len(program_ids) or any(
        len(row) != len(state_ids) for row in bounds
    ):
        raise ValueError("Correlation matrix does not match its axes")

    weights = [
        [Interval(max(Fraction(), v.lower), max(Fraction(), v.upper)) for v in row]
        for row in bounds
    ]
    proposal = np.asarray([[float(v.lower) for v in row] for row in weights])
    rows, columns = linear_sum_assignment(proposal, maximize=True)
    pairs = [(int(i), int(j)) for i, j in zip(rows, columns, strict=True)]
    verify_assignment(weights, pairs)

    matched = [weights[i][j] for i, j in pairs]
    reference_best = [
        Interval(max(v.lower for v in column), max(v.upper for v in column))
        for column in zip(*weights, strict=True)
    ]
    program_best = [
        Interval(max(v.lower for v in row), max(v.upper for v in row))
        for row in weights
    ]

    return {
        "reference_one_to_one": measured_mean(context, matched, len(state_ids)),
        "reference_best": measured_mean(context, reference_best, len(state_ids)),
        "program_best": measured_mean(context, program_best, len(program_ids)),
        "symmetric_one_to_one": measured_mean(
            context, matched, max(len(program_ids), len(state_ids))
        ),
        "pairs": [[program_ids[i], state_ids[j]] for i, j in pairs],
        "program_ids": list(program_ids),
        "state_ids": list(state_ids),
        "matrix": [[[str(v.lower), str(v.upper)] for v in row] for row in bounds],
    }


def grade_population(
    context: StageContext[DiagnosticConfig],
    mean_z: Bounds,
    welch_t: Bounds,
    program_ids: tuple[int, ...],
    state_ids: tuple[int, ...],
) -> SignatureGrades:
    """Evaluate both signatures on exactly the selected program rows."""
    return {
        "mean_z_difference": grade_programs(
            context, [mean_z[i] for i in program_ids], program_ids, state_ids
        ),
        "welch_t": grade_programs(
            context, [welch_t[i] for i in program_ids], program_ids, state_ids
        ),
    }


def compare_bank(
    context: StageContext[DiagnosticConfig],
    bank: ConsensusBank,
    reference: ReferenceBank,
) -> CoverageGrades:
    """Reuse one exact correlation grid per signature for both populations."""
    left, right = align_gene_axes(bank, reference)
    programs = bank.centers[:, left]
    mean_z = rank_correlations(programs, reference.mean_z_difference[:, right])
    welch_t = rank_correlations(programs, reference.welch_t[:, right])
    all_programs = tuple(range(len(programs)))

    return {
        "all": grade_population(
            context, mean_z, welch_t, all_programs, reference.states
        ),
        "covered": grade_population(
            context, mean_z, welch_t, bank.covered, reference.states
        ),
    }


@diagnostic(config=DiagnosticConfig)
def grade_dixit_banks(context: StageContext[DiagnosticConfig]) -> None:
    """Grade each authenticated bank against each frozen reference."""
    banks = {
        condition: read_consensus(context, condition, digest)
        for condition, digest in FIT_DIGESTS.items()
    }
    report: dict[str, dict[str, CoverageGrades]] = {}

    for label, source in REFERENCES.items():
        reference = read_reference(context, label, source["sha256"])
        comparisons: dict[str, CoverageGrades] = {}

        for condition, bank in banks.items():
            result = compare_bank(context, bank, reference)
            comparisons[condition] = result
            all_score = result["all"]["mean_z_difference"]["reference_one_to_one"]
            covered_score = result["covered"]["mean_z_difference"][
                "reference_one_to_one"
            ]
            print(
                f"{label}/{condition}: "
                f"all={all_score['value']:.6f}, covered={covered_score['value']:.6f}",
                flush=True,
            )

        report[label] = comparisons

    context.outputs["grade"].write_text(json.dumps(report, separators=(",", ":")))
