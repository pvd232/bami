"""Shared held-out fidelity and disjoint restart-half recovery diagnostics."""

import json
import struct
import subprocess
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from math import isqrt
from pathlib import Path
from random import Random
from typing import TypedDict

import numpy as np
import torch
from numpy.typing import NDArray
from scipy.optimize import linear_sum_assignment
from viper.config import DiagnosticConfig
from viper.metrics import metric
from viper.stages import StageContext, diagnostic

from bami.data.cnmf_background import refit_background_usage, signed_feature_axis
from bami.data.cnmf_nuisance import DEVELOPMENT_SHA256, TRAIN_SHA256
from bami.data.cnmf_representation import RepresentationConfig, transform_expression
from bami.data.control_programs import (
    ControlProgramFitConfig,
    _refit_cell_program_weights,
)
from bami.diagnostics.candidate_density import density_scores
from bami.diagnostics.cnmf_bank_scores import POLICIES, VERIFIERS, cluster
from bami.diagnostics.cnmf_dixit_grade import measured_mean
from bami.diagnostics.consensus_matching import (
    enclosure_matrix,
    integer_rows,
    verify_assignment,
)
from bami.diagnostics.consensus_recovery import restart_partitions
from bami.diagnostics.portable_reference import units
from bami.diagnostics.restart_similarity import Interval
from bami.proofs import Recovery

SCALE = 1 << 128
SCREEN_INDICES = tuple(Random(9).sample(range(462), 32))
RIDGE = 1.0


@metric(specification=Recovery.average)
def common_target_mse(score_sum: Fraction, partitions: Fraction) -> Fraction:
    """Mean squared error: exact squared residual sum over the number of coordinates."""
    return score_sum / partitions


def exact_rmse(
    context: StageContext[DiagnosticConfig],
    target: NDArray[np.float32],
    prediction: NDArray[np.float32],
) -> dict[str, object]:
    """Cross-check an exact binary32 residual sum and RMSE enclosure in Lean."""
    if target.shape != prediction.shape or target.size == 0:
        raise ValueError("Mismatched or empty fidelity coordinates")
    if target.dtype.str != "<f4" or prediction.dtype.str != "<f4":
        raise ValueError("Expected binary32 coordinates")
    if not np.isfinite(target).all() or not np.isfinite(prediction).all():
        raise ValueError("Nonfinite fidelity coordinates")

    n = target.size
    a = np.ascontiguousarray(target).view("<u4").reshape(-1)
    b = np.ascontiguousarray(prediction).view("<u4").reshape(-1)
    total = sum((units(int(x)) - units(int(y))) ** 2 for x, y in zip(a, b, strict=True))
    radicand = total * SCALE * SCALE
    denominator = n * (1 << 298)
    root = isqrt(radicand // denominator)
    end = root + int(root * root * denominator != radicand)
    lower, upper = Fraction(root, SCALE), Fraction(end, SCALE)

    checker = Path(__file__).resolve().parents[3] / "lean/.lake/build/bin/cnmfFidelity"
    packet = struct.pack("<I", n) + a.tobytes() + b.tobytes()
    result = subprocess.run(
        [str(checker)], input=packet, stdout=subprocess.PIPE, check=True
    )
    observed = json.loads(result.stdout)
    if (
        int(observed[0]) != total
        or int(observed[1]) != n
        or Fraction(observed[2]) != lower
        or Fraction(observed[3]) != upper
    ):
        raise ValueError("Lean fidelity replay disagrees")
    mse = context.evaluate(
        common_target_mse,
        Fraction(total, 1 << 298),
        Fraction(n),
        require_certified=True,
    )
    if mse.exact("value") != Fraction(total, denominator):
        raise ValueError("MSE certificate differs")
    return {
        "entries": n,
        "mse": str(mse.exact("value")),
        "mse_ref": mse.ref.digest,
        "rmse_lower": str(lower),
        "rmse_upper": str(upper),
        "rmse": float(lower),
        "checker_sha256": sha256(checker.read_bytes()).hexdigest(),
        "checker_input_sha256": sha256(packet).hexdigest(),
        "checker_output_sha256": sha256(result.stdout).hexdigest(),
    }


def read_partition(
    context: StageContext[DiagnosticConfig],
    name: str,
    digest: str,
) -> tuple[torch.Tensor, torch.Tensor, np.ndarray, np.ndarray]:
    """Read one exact CNMF-02 partition without touching confirmation data."""
    raw = context.input_file(name).read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError("Prepared partition digest differs")
    with np.load(BytesIO(raw), allow_pickle=False) as archive:
        counts = torch.from_numpy(archive["counts"]).to("cuda", dtype=torch.float32)
        libraries = torch.from_numpy(archive["library_sizes"]).to(
            "cuda", dtype=torch.float64
        )
        cells = archive["cell_ids"]
        genes = archive["gene_ids"]
    return counts, libraries, cells, genes


def decode_bank(
    context: StageContext[DiagnosticConfig],
) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray], str, str]:
    """Bind the consensus to its previously verified candidate bytes."""
    candidate_raw = context.input_file("candidates").read_bytes()
    fit_raw = context.input_file("consensus").read_bytes()
    digest, fit_digest = sha256(candidate_raw).hexdigest(), sha256(fit_raw).hexdigest()
    with (
        np.load(BytesIO(candidate_raw), allow_pickle=False) as a,
        np.load(BytesIO(fit_raw), allow_pickle=False) as fit,
    ):
        candidates = {key: a[key] for key in a.files}
        bank = {key: fit[key] for key in fit.files}
    signed = "feature_ids" in candidates
    if signed and (
        "feature_ids" not in bank
        or not np.array_equal(
            candidates["feature_ids"], signed_feature_axis(candidates["gene_ids"])
        )
        or not np.array_equal(candidates["feature_ids"], bank["feature_ids"])
    ):
        raise ValueError("Consensus signed feature binding failed")
    width = 4000 if signed else 2000
    if (
        str(bank["candidate_sha256"].item()) != digest
        or not np.array_equal(bank["gene_ids"], candidates["gene_ids"])
        or candidates["programs"].shape != (12, 30, width)
    ):
        raise ValueError("Consensus binding failed")
    return candidates, bank, digest, fit_digest


def ridge_prediction(
    train: torch.Tensor,
    development: torch.Tensor,
    target_train: torch.Tensor,
    centers: NDArray[np.float32],
    *,
    background: NDArray[np.float32] | None = None,
) -> NDArray[np.float32]:
    """Fit fixed-basis usage separately and apply a training-only ridge decoder."""
    if centers.shape[0] == 0:
        raise ValueError("Empty fidelity bank")
    rowsums = centers.sum(axis=1, dtype=np.float64)
    if np.any(rowsums <= 0):
        raise ValueError("Zero consensus norm")
    H = np.ascontiguousarray(centers / rowsums[:, None], dtype=np.float32)
    cfg = ControlProgramFitConfig(
        n_programs=len(H),
        n_restarts=12,
        max_iterations=500,
        program_regularization=0.0,
        cell_weight_regularization=0.0,
    )
    if background is None:
        train_usage, _ = _refit_cell_program_weights(train, H, cfg)
        dev_usage, _ = _refit_cell_program_weights(development, H, cfg)
    else:
        basis = torch.as_tensor(H, dtype=train.dtype, device=train.device)
        fixed_background = torch.as_tensor(
            background, dtype=train.dtype, device=train.device
        )
        train_usage = refit_background_usage(train, basis, fixed_background, cfg)
        dev_usage = refit_background_usage(development, basis, fixed_background, cfg)
    U = train_usage.to(torch.float64)
    T = target_train.to(torch.float64)
    u_mean, t_mean = U.mean(dim=0), T.mean(dim=0)
    centered_u, centered_t = U - u_mean, T - t_mean
    gram = centered_u.T @ centered_u
    gram.diagonal().add_(RIDGE)
    theta = torch.linalg.solve(gram, centered_u.T @ centered_t)
    intercept = t_mean - u_mean @ theta
    prediction = dev_usage.to(torch.float64) @ theta + intercept
    return prediction.to(torch.float32).cpu().numpy()


@diagnostic(config=DiagnosticConfig)
def score_fidelity(context: StageContext[DiagnosticConfig]) -> None:
    """Compare both density policies on one held-out normalized-log target."""
    candidates, bank, digest, fit_digest = decode_bank(context)
    arm = str(candidates["arm"].item())
    x, l, train_cells, train_genes = read_partition(context, "train", TRAIN_SHA256)
    d, dl, dev_cells, dev_genes = read_partition(
        context, "development", DEVELOPMENT_SHA256
    )
    if (
        not np.array_equal(train_cells, candidates["cell_ids"])
        or not np.array_equal(train_genes, candidates["gene_ids"])
        or not np.array_equal(dev_genes, train_genes)
        or np.intersect1d(train_cells, dev_cells).size
    ):
        raise ValueError("Fidelity axes disagree with training")
    cfg = RepresentationConfig(
        library_normalize=arm[1] == "1",
        log1p=arm[3] == "1",
        variance_scale=arm[5] == "1",
        n_restarts=12,
        n_programs=30,
        max_iterations=500,
    )
    target_cfg = RepresentationConfig(
        library_normalize=True, log1p=True, variance_scale=False
    )
    target_train, target_sd = transform_expression(x, l, target_cfg)
    target_dev, _ = transform_expression(d, dl, target_cfg, training_sd=target_sd)
    train, sd = transform_expression(x, l, cfg, consume_counts=True)
    if not np.array_equal(sd.cpu().numpy(), candidates["training_sd"]):
        raise ValueError("Training SD differs from producer")
    development, _ = transform_expression(
        d, dl, cfg, training_sd=sd, consume_counts=True
    )
    target = np.ascontiguousarray(target_dev.cpu().numpy())

    report: dict[str, object] = {}
    predictions: dict[str, np.ndarray] = {
        "target": target,
        "cell_ids": dev_cells,
        "gene_ids": dev_genes,
    }
    for policy in POLICIES:
        centers = bank[f"{policy}_centers"]
        covered = np.flatnonzero(10 * bank[f"{policy}_counts"] >= 84)
        populations: dict[str, object] = {}
        for name, ids in (("all", np.arange(30)), ("covered", covered)):
            if len(ids) == 0:
                populations[name] = None
                continue
            prediction = ridge_prediction(
                train, development, target_train, centers[ids]
            )
            predictions[f"{policy}_{name}"] = prediction
            populations[name] = exact_rmse(context, target, prediction)
            print(
                f"{arm}/{policy}/{name}: common-target fidelity verified.", flush=True
            )
        report[policy] = populations
    with context.outputs["predictions"].open("wb") as stream:
        np.savez(stream, allow_pickle=False, **predictions)
    context.outputs["fidelity"].write_text(
        json.dumps(
            {
                "candidate_sha256": digest,
                "consensus_sha256": fit_digest,
                "arm": arm,
                "decoder_ridge": RIDGE,
                "report": report,
            },
            separators=(",", ":"),
        )
    )


def match_centers(
    left: NDArray[np.float32], right: NDArray[np.float32]
) -> tuple[list[Interval], list[list[int]]]:
    """Exact signed cosine enclosures and interval-dual assignment verification."""
    if len(left) == 0 or len(right) == 0:
        return [], []
    bounds = enclosure_matrix(list(integer_rows(left)), list(integer_rows(right)))
    ii, jj = linear_sum_assignment(
        np.asarray([[float(v.lower) for v in row] for row in bounds]),
        maximize=True,
    )
    pairs = [(int(i), int(j)) for i, j in zip(ii, jj, strict=True)]
    verify_assignment(bounds, pairs)
    return [bounds[i][j] for i, j in pairs], [[i, j] for i, j in pairs]


class SplitMean(TypedDict):
    lower: str
    upper: str
    value: float
    denominator: int


def split_mean(
    values: list[Interval],
    denominator: int,
    packets: list[list[int]],
    expected: list[tuple[Fraction, Fraction]],
) -> SplitMean:
    """Compute exact endpoints for one later batch Lean replay."""
    if denominator <= 0 or len(values) > denominator:
        raise ValueError("Invalid split population")
    lo = sum((v.lower for v in values), Fraction())
    hi = sum((v.upper for v in values), Fraction())
    packets.append(
        [lo.numerator, lo.denominator, hi.numerator, hi.denominator, denominator]
    )
    lo, hi = lo / denominator, hi / denominator
    expected.append((lo, hi))
    return {
        "lower": str(lo),
        "upper": str(hi),
        "value": float(lo),
        "denominator": denominator,
    }


def replay_split_means(
    packets: list[list[int]], expected: list[tuple[Fraction, Fraction]]
) -> dict[str, str]:
    """Independently check every nonempty split endpoint."""
    checker = VERIFIERS / "cnmfRecoveryMeans"
    packet = json.dumps(packets, separators=(",", ":")).encode()
    result = subprocess.run(
        [str(checker)], input=packet, stdout=subprocess.PIPE, check=True
    )
    actual = [(Fraction(lo), Fraction(hi)) for lo, hi in json.loads(result.stdout)]
    if actual != expected:
        raise ValueError("Split mean batch replay differs")
    return {
        "checker_sha256": sha256(checker.read_bytes()).hexdigest(),
        "checker_input_sha256": sha256(packet).hexdigest(),
        "checker_output_sha256": sha256(result.stdout).hexdigest(),
    }


class SplitRecord(TypedDict):
    split: int
    left_restarts: list[int]
    right_restarts: list[int]
    left_count: int
    right_count: int
    pairs: list[list[int]]
    unmatched: int
    recovery: SplitMean | None
    matched_mean: SplitMean | None


@diagnostic(config=DiagnosticConfig)
def score_split_recovery(context: StageContext[DiagnosticConfig]) -> None:
    """Exactly the same 32 complementary folds for every candidate bank.

    Density and cluster fitting remain separate inside each six-restart half.
    A split contributes zero for unmatched centers, using max(left,right).
    """
    candidates, bank, digest, fit_digest = decode_bank(context)
    seed = int(candidates["seed"].item())
    programs = candidates["programs"]
    partitions = list(restart_partitions())
    reports: dict[str, list[SplitRecord]] = {
        f"{policy}_{population}": []
        for policy in POLICIES
        for population in ("all", "covered")
    }
    packets: list[list[int]] = []
    expected: list[tuple[Fraction, Fraction]] = []
    evidence: dict[str, np.ndarray] = {
        "candidate_sha256": np.asarray(digest),
        "screen_indices": np.asarray(SCREEN_INDICES),
    }
    for position, index in enumerate(SCREEN_INDICES):
        left_ids, right_ids = partitions[index]
        half_fits = []
        for side, restarts in enumerate((left_ids, right_ids)):
            half = np.ascontiguousarray(programs[list(restarts)])
            density = density_scores(
                half, 1, device="cuda", verifier=VERIFIERS / "candidateDensity"
            )
            fits = {policy: cluster(half, density, policy, seed) for policy in POLICIES}
            half_fits.append(fits)
            prefix = f"split_{index}_half_{side}"
            evidence[f"{prefix}_restarts"] = np.asarray(restarts)
            evidence[f"{prefix}_density"] = np.asarray(
                json.dumps(
                    [
                        {
                            "candidate": d.candidate,
                            "lower": str(d.density.lower),
                            "upper": str(d.density.upper),
                            "neighbors": [
                                [n.index, str(n.squared_units)] for n in d.neighbors
                            ],
                        }
                        for d in density
                    ]
                )
            )
            for policy, fit in fits.items():
                key = f"{prefix}_{policy}"
                evidence[f"{key}_labels"] = fit.labels
                evidence[f"{key}_centers"] = fit.centers
                evidence[f"{key}_counts"] = fit.counts
                evidence[f"{key}_starts"] = fit.starts
                evidence[f"{key}_inertias"] = np.asarray([str(i) for i in fit.inertias])
                evidence[f"{key}_iterations"] = np.asarray(fit.iterations)
        for policy in POLICIES:
            left, right = half_fits[0][policy], half_fits[1][policy]
            for pop in ("all", "covered"):
                a = (
                    np.arange(30)
                    if pop == "all"
                    else np.flatnonzero(10 * left.counts >= 42)
                )
                b = (
                    np.arange(30)
                    if pop == "all"
                    else np.flatnonzero(10 * right.counts >= 42)
                )
                values, pairs = match_centers(left.centers[a], right.centers[b])
                denom = max(len(a), len(b))
                recovery = (
                    split_mean(values, denom, packets, expected) if denom else None
                )
                matched = (
                    split_mean(values, len(values), packets, expected)
                    if values
                    else None
                )
                reports[f"{policy}_{pop}"].append(
                    {
                        "split": index,
                        "left_restarts": list(left_ids),
                        "right_restarts": list(right_ids),
                        "left_count": len(a),
                        "right_count": len(b),
                        "pairs": [[int(a[i]), int(b[j])] for i, j in pairs],
                        "unmatched": abs(len(a) - len(b)),
                        "recovery": recovery,
                        "matched_mean": matched,
                    }
                )
        print(f"{bank['arm'].item()}: split {position + 1}/32 verified.", flush=True)
    replay = replay_split_means(packets, expected)
    evidence["mean_packets"] = np.asarray(json.dumps(packets))
    with context.outputs["split_fits"].open("wb") as stream:
        np.savez(stream, allow_pickle=False, **evidence)
    summary: dict[str, object] = {}
    for name, records in reports.items():
        # Every split must be represented. Empty/empty is explicitly undefined.
        values = [record["recovery"] for record in records]
        if len(values) != 32 or any(value is None for value in values):
            summary[name] = None
        else:
            intervals = [
                Interval(Fraction(v["lower"]), Fraction(v["upper"]))
                for v in values
                if v is not None
            ]
            summary[name] = measured_mean(context, intervals, 32)
    context.outputs["recovery"].write_text(
        json.dumps(
            {
                "candidate_sha256": digest,
                "consensus_sha256": fit_digest,
                "arm": str(bank["arm"].item()),
                "screen_indices": list(SCREEN_INDICES),
                "mean_replay": replay,
                "summary": summary,
                "splits": reports,
            },
            separators=(",", ":"),
        )
    )
