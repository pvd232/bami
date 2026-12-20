"""Pulver phase recovery and shared gene-identity permutation controls."""

import json
from csv import DictReader
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from io import BytesIO, StringIO

import numpy as np
import torch
from numpy.typing import NDArray
from scipy.optimize import linear_sum_assignment
from scipy.stats import false_discovery_control, mannwhitneyu, rankdata
from viper.config import DiagnosticConfig
from viper.stages import StageContext, diagnostic

from bami.data.k562_phase_enrichment import PHASES
from bami.diagnostics.cnmf_filter_scores import cosine_endpoint_mean

type FloatMatrix = NDArray[np.float64]
type IntMatrix = NDArray[np.int64]
type BoolMatrix = NDArray[np.bool_]

POLICIES = ("primary", "unfiltered")
TRAIN_SHA256 = "957eb247d50a66f776549d6c1a4fd6c64ff8ff8cfa7b57ce8f199320b9dd3ee3"


class PulverConfig(DiagnosticConfig):
    """Freeze the input inventory and permutation count."""

    bank_names: tuple[str, ...]
    permutations: int = 1000
    seed: int = 9


@dataclass(frozen=True)
class Bank:
    """Preserve original cluster IDs, distinct restart counts and gene order."""

    name: str
    policy: str
    genes: tuple[str, ...]
    weights: FloatMatrix
    counts: IntMatrix


def canonical_genes(values: NDArray[np.generic]) -> tuple[str, ...]:
    """Canonicalize Ensembl version suffixes and reject coordinate collisions."""
    if values.ndim != 1:
        raise ValueError("Expected a one-dimensional gene axis")
    genes = tuple(str(value).split(".")[0] for value in values)
    if len(set(genes)) != len(genes):
        raise ValueError("Duplicate gene identities")
    return genes


def read_banks(raw: bytes, name: str) -> list[Bank]:
    """Decode both frozen density policies; independently check coverage counts."""
    banks: list[Bank] = []
    with np.load(BytesIO(raw), allow_pickle=False) as archive:
        genes = canonical_genes(archive["gene_ids"])
        for policy in POLICIES:
            weights = np.asarray(archive[f"{policy}_centers"], dtype=np.float64)
            counts = np.asarray(archive[f"{policy}_counts"], dtype=np.int64)
            labels = archive[f"{policy}_labels"]
            if (
                weights.shape != (30, len(genes))
                or not np.isfinite(weights).all()
                or np.any(weights < 0)
                or counts.shape != (30,)
                or labels.shape != (12, 30)
                or labels.dtype.kind not in "iu"
                or np.any((labels < -1) | (labels >= 30))
            ):
                raise ValueError(f"Invalid bank inventory: {name}/{policy}")
            distinct = (labels[:, :, None] == np.arange(30)).any(axis=1).sum(axis=0)
            if not np.array_equal(counts, distinct):
                raise ValueError("Distinct restart coverage disagrees")
            banks.append(Bank(name, policy, genes, weights, counts))
    return banks


def training_strata(raw: bytes, genes: tuple[str, ...]) -> IntMatrix:
    """Stratify genes by discovery-training prevalence and normalized variance."""
    if sha256(raw).hexdigest() != TRAIN_SHA256:
        raise ValueError("Training partition digest differs")
    with np.load(BytesIO(raw), allow_pickle=False) as archive:
        source_genes = canonical_genes(archive["gene_ids"])
        lookup = {gene: i for i, gene in enumerate(source_genes)}
        cols = [lookup[gene] for gene in genes]
        counts = np.asarray(archive["counts"][:, cols], dtype=np.float64)
        sizes = np.asarray(archive["library_sizes"], dtype=np.float64)
    if counts.ndim != 2 or sizes.shape != (len(counts),) or np.any(sizes <= 0):
        raise ValueError("Invalid training cells or library sizes")
    prevalence = (counts > 0).mean(axis=0)
    variance = (counts * (10000 / sizes[:, None])).var(axis=0)
    strata = []
    for values in (prevalence, variance):
        # Equal values receive the same quartile. All strata are frozen before grading.
        ranks = rankdata(values, method="average")
        strata.append(np.minimum(3, (4 * (ranks - 1) / len(genes)).astype(np.int64)))
    return 4 * strata[0] + strata[1]


def permutation_indices(
    width: int, replicates: int, seed: int, strata: IntMatrix | None
) -> IntMatrix:
    """Use the same permutations for every bank; preserve stratum membership."""
    if width < 2 or replicates < 1:
        raise ValueError("Invalid permutation population")
    groups = (
        [np.arange(width, dtype=np.int64)]
        if strata is None
        else [np.flatnonzero(strata == group) for group in np.unique(strata)]
    )
    result = np.tile(np.arange(width, dtype=np.int64), (replicates, 1))
    rng = np.random.default_rng(seed)
    for row in result:
        for group in groups:
            row[group] = rng.permutation(group)
    return result


def doubled_ranks(weights: FloatMatrix) -> IntMatrix:
    """Return exact integer doubled average ranks, including ties."""
    ranks = 2 * rankdata(weights, method="average", axis=1)
    words = ranks.astype(np.int64)
    if not np.array_equal(words, ranks):
        raise ArithmeticError("Rank grid violation")
    if not np.all(words.sum(axis=1) == weights.shape[1] * (weights.shape[1] + 1)):
        raise ArithmeticError("Rank inventory violation")
    return words


def effects(rank_sums: IntMatrix, membership: BoolMatrix) -> FloatMatrix:
    """Return rank-biserial effects from exact doubled-rank sums."""
    n = membership.sum(axis=0, dtype=np.int64)
    m = membership.shape[0] - n
    if np.any(n == 0) or np.any(m == 0):
        raise ValueError("Undefined phase membership")
    # 2U = doubled rank sum - n(n+1); effect = 2U/(nm)-1.
    return (rank_sums - n * (n + 1) - n * m) / (n * m)


def matching(matrix: FloatMatrix) -> tuple[list[tuple[int, int]], float]:
    """Maximize positive one-to-one phase correspondence; unmatched phases score zero."""
    weights = np.maximum(matrix, 0.0)
    rows, cols = linear_sum_assignment(weights, maximize=True)
    pairs = [(int(i), int(j)) for i, j in zip(rows, cols, strict=True)]
    return pairs, float(weights[rows, cols].sum() / weights.shape[1])


def null_membership(membership: BoolMatrix, indices: IntMatrix) -> torch.Tensor:
    """Arrange all permutation phase masks as a single resident CUDA matrix."""
    # Each column contains only zero or one; float32 integers are exact here.
    masks = np.ascontiguousarray(
        membership[indices].transpose(1, 0, 2).reshape(len(membership), -1),
        dtype=np.float32,
    )
    return torch.from_numpy(masks).to("cuda")


def null_rank_sums(
    ranks: IntMatrix, membership: BoolMatrix, indices: IntMatrix, masks: torch.Tensor
) -> IntMatrix:
    """Calculate integer rank sums by CUDA GEMM with end-to-end integer bounds.

    Every nonnegative term and partial sum is at most 2*p*p, below 2**24.
    Full FP32 multiplication and addition therefore represent these sums exactly.
    Cross-check selected complete permutation matrices against CPU integer arithmetic.
    This numerical check is separate from formal certification of the endpoint.
    """
    p = ranks.shape[1]
    if 2 * p * p >= 2**24:
        raise ArithmeticError("Float32 exact integer accumulation bound exceeded")
    torch.set_float32_matmul_precision("highest")
    gpu = torch.from_numpy(ranks.astype(np.float32)).to("cuda")
    value = (gpu @ masks).cpu().numpy().reshape(len(ranks), len(indices), len(PHASES))
    words = value.astype(np.int64)
    if not np.array_equal(words, value):
        raise ArithmeticError("Noninteger GPU rank sum")
    for k in {0, len(indices) // 2, len(indices) - 1}:
        expected = ranks @ membership[indices[k]].astype(np.int64)
        if not np.array_equal(words[:, k, :], expected):
            raise ArithmeticError("CPU/GPU rank-sum mismatch")
    return words


def summarize_null(values: FloatMatrix, observed: float) -> dict[str, object]:
    """Persist every null score and calibrated one-sided empirical tail."""
    return {
        "scores": values.tolist(),
        "mean": float(values.mean()),
        "q95": float(np.quantile(values, 0.95)),
        "effect_above_null": observed - float(values.mean()),
        "p": (1 + int(np.count_nonzero(values >= observed))) / (len(values) + 1),
    }


@diagnostic(config=PulverConfig)
def grade_pulver(context: StageContext[PulverConfig]) -> None:
    """Compare frozen banks with independent phase labels and matched null controls."""
    banks = [
        bank
        for name in context.config.bank_names
        for bank in read_banks(context.input_file(name).read_bytes(), name)
    ]
    raw_reference = context.input_file("pulver").read_bytes()
    table: dict[str, str] = {}
    for row in DictReader(StringIO(raw_reference.decode("utf-8"))):
        gene = row["ensembl"].split(".")[0]
        if gene in table:
            raise ValueError("Duplicate Pulver gene")
        table[gene] = row["phase_assigned"] if row["rhythmic"] == "True" else ""

    # One ordered background for every bank and both policies.
    shared = set(table).intersection(*(set(bank.genes) for bank in banks))
    genes = tuple(gene for gene in banks[0].genes if gene in shared)
    if len(genes) < 2:
        raise ValueError("Insufficient common genes")
    membership = np.asarray(
        [[table[gene] == phase for phase in PHASES] for gene in genes],
        dtype=np.bool_,
    )
    strata = training_strata(context.input_file("training").read_bytes(), genes)
    n = membership.sum(axis=0, dtype=np.int64)
    denominator = n * (len(genes) - n)
    if np.any(denominator == 0):
        raise ValueError("Empty phase or background")
    designs = {
        "unrestricted": permutation_indices(
            len(genes), context.config.permutations, context.config.seed, None
        ),
        "matched": permutation_indices(
            len(genes), context.config.permutations, context.config.seed, strata
        ),
    }
    masks = {
        kind: null_membership(membership, design) for kind, design in designs.items()
    }
    report: list[dict[str, object]] = []
    joint_p: list[float] = []
    for bank in banks:
        lookup = {gene: i for i, gene in enumerate(bank.genes)}
        weights = bank.weights[:, [lookup[gene] for gene in genes]]
        ranks = doubled_ranks(weights)
        observed_sums = ranks @ membership.astype(np.int64)
        observed = effects(observed_sums, membership)
        nulls = {
            kind: effects(
                null_rank_sums(ranks, membership, design, masks[kind]), membership
            )
            for kind, design in designs.items()
        }
        for population, ids in (
            ("all", np.arange(len(weights))),
            ("covered", np.flatnonzero(10 * bank.counts >= 84)),
        ):
            if not len(ids):
                raise ValueError("Empty eligible bank population")
            matrix = observed[ids]
            pairs, score = matching(matrix)
            # The exact observed endpoint uses rational rank effects and a certified mean.
            numerator = observed_sums[ids] - n * (n + 1) - denominator
            total = sum(
                (
                    max(Fraction(), Fraction(int(numerator[i, j]), int(denominator[j])))
                    for i, j in pairs
                ),
                Fraction(),
            )
            result = context.evaluate(
                cosine_endpoint_mean,
                total,
                Fraction(len(PHASES)),
                require_certified=True,
            )
            if abs(float(result.value) - score) > 1e-12:
                raise ArithmeticError("Certified mean and numerical score disagree")

            # Descriptive significance: correlated genes constrain interpretation.
            pvalues = np.asarray(
                [
                    mannwhitneyu(
                        weights[ids][:, membership[:, j]],
                        weights[ids][:, ~membership[:, j]],
                        alternative="greater",
                        axis=1,
                        method="asymptotic",
                    ).pvalue
                    for j in range(len(PHASES))
                ],
                dtype=np.float64,
            ).T
            adjusted = false_discovery_control(pvalues.ravel(), method="bh").reshape(
                pvalues.shape
            )
            joint_p.extend(float(x) for x in pvalues.ravel())
            null_report: dict[str, object] = {}
            for kind, tensor in nulls.items():
                values = np.asarray(
                    [
                        matching(tensor[ids, r, :])[1]
                        for r in range(context.config.permutations)
                    ],
                    dtype=np.float64,
                )
                null_report[kind] = summarize_null(values, score)
            report.append(
                {
                    "bank": bank.name,
                    "policy": bank.policy,
                    "population": population,
                    "cluster_ids": ids.tolist(),
                    "rank_effects": matrix.tolist(),
                    "pvalues": pvalues.tolist(),
                    "adjusted": adjusted.tolist(),
                    "significant_programs": int((adjusted < 0.05).any(axis=1).sum()),
                    "significant_phases": int((adjusted < 0.05).any(axis=0).sum()),
                    "best_per_phase": np.maximum(matrix.max(axis=0), 0).tolist(),
                    "matching": [[int(ids[i]), PHASES[j]] for i, j in pairs],
                    "matching_mean": float(result.value),
                    "matching_mean_exact": str(result.exact("value")),
                    "matching_mean_ref": result.ref.digest,
                    "null": null_report,
                }
            )
            print(
                f"{bank.name}/{bank.policy}/{population}: {len(ids)} programs; "
                f"Pulver matching={score:.6f}",
                flush=True,
            )

    # Apply one additional joint correction over all reported comparisons.
    joint = false_discovery_control(np.asarray(joint_p), method="bh")
    offset = 0
    for row in report:
        shape = np.asarray(row["pvalues"]).shape
        size = int(np.prod(shape))
        row["joint_adjusted"] = joint[offset : offset + size].reshape(shape).tolist()
        offset += size
    context.outputs["phase_scores"].write_text(
        json.dumps(
            {
                "genes": genes,
                "phases": PHASES,
                "phase_gene_counts": n.tolist(),
                "gene_strata": strata.tolist(),
                "permutation_seed": context.config.seed,
                "permutations": context.config.permutations,
                "report": report,
            },
            separators=(",", ":"),
        )
    )
