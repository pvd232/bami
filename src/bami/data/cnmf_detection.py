"""Disentangle detection and expression in matched CNMF-03c candidate banks."""

import json
from hashlib import sha256

import numpy as np
import torch
from typing_extensions import TypedDict
from viper.config import DiagnosticConfig
from viper.stages import StageContext, build, diagnostic

from bami.data.cnmf_background import fit_poisson_rates, signed_feature_axis
from bami.data.cnmf_nuisance import (
    DEVELOPMENT_SHA256,
    TRAIN_SHA256,
    CoefficientConfig,
    authenticate,
    read_training_expression,
)
from bami.data.cnmf_representation import RepresentationConfig, transform_expression
from bami.data.control_programs import _fit_nmf_restarts
from bami.diagnostics.cnmf_bank_scores import POLICIES
from bami.diagnostics.cnmf_secondary_scores import (
    RIDGE,
    decode_bank,
    exact_rmse,
    read_partition,
    ridge_prediction,
)

ARMS = (
    "detection",
    "detection_scaled_guarded",
    "detection_centered",
    "detection_poisson",
    "detection_nb10",
    "linear_zero",
    "linear_detected",
    "nb10_zero",
    "nb10_detected",
    "linear_double",
    "nb10_full",
    "detection_mle",
    "detection_mle_double",
)
COEFFICIENT_SHA256 = "2a0d6dcd7eda44308ad4c135e7388594b8bc4a848c626f18150e1edb124092d9"


class DetectionFields(TypedDict, total=False, closed=True):
    frequency: np.ndarray
    detection_sd: np.ndarray
    rates: np.ndarray
    training_sd: np.ndarray
    intercept: np.ndarray
    feature_ids: np.ndarray
    detection_rates: np.ndarray


class DetectionConfig(CoefficientConfig):
    """Freeze one detection mechanism and the paired original NMF settings."""

    mechanism: str


def training_parameters(
    counts: torch.Tensor,
    exposure: torch.Tensor,
    sd: torch.Tensor,
    intercept: torch.Tensor,
) -> dict[str, torch.Tensor]:
    """Estimate all gene parameters exclusively from training cells."""
    detected = (counts > 0).to(torch.float64)
    frequency = detected.mean(dim=0)
    variance = frequency * (1 - frequency)
    detection_sd = torch.where(variance > 0, variance.sqrt(), torch.ones_like(variance))
    return {
        "frequency": frequency,
        "detection_sd": detection_sd,
        "rates": fit_poisson_rates(counts, exposure),
        "training_sd": sd,
        "intercept": intercept,
    }


@torch.no_grad()
def fit_detection_rates(counts: torch.Tensor, exposure: torch.Tensor) -> torch.Tensor:
    r"""Fit the strictly convex smoothed Bernoulli exposure likelihood.

    A_ig = 1[C_ig > 0], x_i = L_i / mean(L), and p_ig = 1-exp(-x_i t_g).
    Add half a detected and half an undetected pseudo-cell at x=1.
    The derivative is sum_{A=0} x + 1/2 - sum_{A=1} x/expm1(x t)
    - 1/(2 expm1(t)). Its derivative is strictly positive.
    Solve the independent bracketed roots by binary64 bisection.
    """
    if (
        counts.ndim != 2
        or exposure.shape != (counts.shape[0],)
        or exposure.dtype != torch.float64
        or (exposure <= 0).any().item()
        or not torch.isfinite(exposure).all().item()
    ):
        raise ValueError("Invalid Bernoulli exposure axes")
    average = exposure.mean()
    x = (exposure / average)[:, None]
    detected = counts > 0
    zero_exposure = ((~detected) * x).sum(dim=0) + 0.5

    def reciprocal_expm1(z: torch.Tensor) -> torch.Tensor:
        return torch.exp(-z) / (-torch.expm1(-z))

    def gradient(t: torch.Tensor) -> torch.Tensor:
        detected_term = (detected * x * reciprocal_expm1(x * t)).sum(dim=0)
        return zero_exposure - detected_term - 0.5 * reciprocal_expm1(t)

    lo = torch.full_like(zero_exposure, 1e-8)
    hi = torch.full_like(zero_exposure, 1e4)
    if (gradient(lo) >= 0).any().item() or (gradient(hi) <= 0).any().item():
        raise ValueError("Bernoulli likelihood root outside frozen bracket")
    for _ in range(48):
        mid = (lo + hi) * 0.5
        below = gradient(mid) < 0
        lo = torch.where(below, mid, lo)
        hi = torch.where(below, hi, mid)
    rates = (lo + hi) * (0.5 / average)
    if not torch.isfinite(rates).all().item() or (rates <= 0).any().item():
        raise ValueError("Invalid detection likelihood optimum")
    return rates


def representation(
    counts: torch.Tensor,
    exposure: torch.Tensor,
    p: dict[str, torch.Tensor],
    mechanism: str,
) -> torch.Tensor:
    r"""Encode the nonnegative coordinates for one predeclared mechanism.

    For A=1[C>0], p=1-P(C=0), Bernoulli residuals are
    (A-p)/sqrt(p(1-p)). Poisson and NB(theta=10) zero probabilities
    use the same frozen count rate. Signed residuals are split into
    positive and negative magnitudes; selective arms retain the
    negative magnitude only on the named detection stratum.
    """
    if mechanism not in ARMS:
        raise ValueError(f"Unknown mechanism: {mechanism}")
    mask = counts > 0
    detected = mask.to(torch.float32)
    if mechanism == "detection":
        return detected
    if mechanism == "detection_scaled_guarded":
        return detected / p["detection_sd"].to(torch.float32)
    if mechanism == "detection_centered":
        residual = detected - p["frequency"].to(torch.float32)
    elif mechanism in (
        "detection_poisson",
        "detection_nb10",
        "detection_mle",
        "detection_mle_double",
    ):
        rates = (
            p["detection_rates"]
            if mechanism.startswith("detection_mle")
            else p["rates"]
        )
        mean = exposure[:, None] * rates
        log_zero = (
            -10 * torch.log1p(mean / 10) if mechanism == "detection_nb10" else -mean
        )
        probability = (-torch.expm1(log_zero)).clamp(1e-8, 1 - 1e-8)
        variance = probability * (1 - probability)
        residual = (
            ((detected - probability) / variance.sqrt())
            .clamp(-10, 10)
            .to(torch.float32)
        )
    elif mechanism.startswith("linear_"):
        normalized = counts * (10_000 / exposure).to(torch.float32)[:, None]
        residual = normalized / p["training_sd"].to(torch.float32) - p["intercept"]
    else:
        mean = exposure[:, None] * p["rates"]
        residual = ((counts - mean) / (mean + mean.square() / 10).sqrt()).to(
            torch.float32
        )
    positive = residual.clamp_min(0)
    negative = (-residual).clamp_min(0)
    if mechanism.endswith("_zero"):
        negative = negative * (~mask)
    elif mechanism.endswith("_detected"):
        negative = negative * mask
    elif mechanism in ("linear_double", "detection_mle_double"):
        negative = 2 * negative
    return torch.cat((positive, negative), dim=1)


def mass_summary(matrix: torch.Tensor, reference: torch.Tensor) -> dict[str, float]:
    """Measure nonnegative coordinate mass and sparsity in explicit input units."""
    return {
        "mass": float(matrix.sum(dtype=torch.float64).item()),
        "mass_ratio_to_101": float(
            matrix.sum(dtype=torch.float64).item()
            / reference.sum(dtype=torch.float64).item()
        ),
        "zero_fraction": float((matrix == 0).sum().item() / matrix.numel()),
        "negative_channel_mass": float(
            matrix[:, reference.shape[1] :].sum(dtype=torch.float64).item()
        ),
    }


@build(config=DetectionConfig)
def fit_detection_arm(context: StageContext[DetectionConfig]) -> None:
    """Fit twelve paired NMF restarts with a fixed mechanism and authenticated inputs."""
    cfg = context.config
    if (cfg.n_restarts, cfg.n_programs, cfg.max_iterations) != (12, 30, 500):
        raise ValueError("Unmatched fit protocol")
    if cfg.program_regularization or cfg.cell_weight_regularization:
        raise ValueError("Expected zero penalties")
    counts, exposure, cells, genes = read_training_expression(context)
    z, sd = transform_expression(counts, exposure, cfg)
    with context.input_file("coefficients").open() as stream:
        authenticate(stream, COEFFICIENT_SHA256)
        with np.load(stream, allow_pickle=False) as archive:
            if (
                str(archive["arm"].item()) != cfg.arm
                or str(archive["untreated_sha256"].item()) != cfg.untreated_sha256
                or not np.array_equal(archive["gene_ids"], genes)
                or not np.array_equal(archive["cell_ids"], cells)
                or not np.array_equal(archive["training_sd"], sd.cpu().numpy())
            ):
                raise ValueError("Coefficient provenance differs")
            intercept = torch.from_numpy(archive["coefficients"][0]).to(counts.device)
            expected_rng = str(archive["initial_rng_sha256"].item())
    params = training_parameters(counts, exposure, sd, intercept)
    if cfg.mechanism.startswith("detection_mle"):
        params["detection_rates"] = fit_detection_rates(counts, exposure)
    x = representation(counts, exposure, params, cfg.mechanism)
    if not torch.isfinite(x).all().item() or (x < 0).any().item():
        raise ValueError("Invalid factor coordinates")
    extra: DetectionFields = {
        "frequency": params["frequency"].cpu().numpy(),
        "detection_sd": params["detection_sd"].cpu().numpy(),
        "rates": params["rates"].cpu().numpy(),
        "training_sd": params["training_sd"].cpu().numpy(),
        "intercept": params["intercept"].cpu().numpy(),
    }
    if "detection_rates" in params:
        extra["detection_rates"] = params["detection_rates"].cpu().numpy()
    if x.shape[1] == 2 * len(genes):
        extra["feature_ids"] = signed_feature_axis(genes)
    mass = mass_summary(x, z)
    del counts, exposure, z
    torch.manual_seed(cfg.seed)
    rng = sha256(torch.cuda.get_rng_state(x.device).cpu().numpy().tobytes()).hexdigest()
    if rng != expected_rng:
        raise ValueError("Paired initial RNG identity differs")
    print(f"{cfg.mechanism}: fitting 12 restarts; mass={mass}", flush=True)
    h, w, rmse, iterations = _fit_nmf_restarts(x, cfg)
    del w, x
    torch.cuda.synchronize()
    raw = h.cpu().numpy()
    norms = np.linalg.norm(raw, axis=2, keepdims=True)
    if np.any(norms <= 0) or not np.isfinite(norms).all():
        raise ValueError("Invalid candidate norms")
    with context.outputs["candidates"].open("wb") as stream:
        np.savez(
            stream,
            programs=np.ascontiguousarray(raw / norms, dtype=np.float32),
            unnormalized_programs=raw,
            program_norms=norms,
            arm=cfg.arm,
            treatment=cfg.mechanism,
            gene_ids=genes,
            cell_ids=cells,
            restart_rmse=rmse.cpu().numpy(),
            iterations=iterations,
            seed=cfg.seed,
            initial_rng_sha256=rng,
            untreated_sha256=cfg.untreated_sha256,
            mass_json=json.dumps(mass),
            **extra,
        )


@diagnostic(config=DiagnosticConfig)
def score_detection_fidelity(context: StageContext[DiagnosticConfig]) -> None:
    """Certify held-out normalized-log prediction error under frozen transforms."""
    candidates, bank, digest, consensus_digest = decode_bank(context)
    mechanism = str(candidates["treatment"].item())
    c, l, train_cells, genes = read_partition(context, "train", TRAIN_SHA256)
    d, dl, dev_cells, dev_genes = read_partition(
        context, "development", DEVELOPMENT_SHA256
    )
    if (
        not np.array_equal(train_cells, candidates["cell_ids"])
        or not np.array_equal(genes, candidates["gene_ids"])
        or not np.array_equal(genes, dev_genes)
        or np.intersect1d(train_cells, dev_cells).size
    ):
        raise ValueError("Fidelity partition axis mismatch")
    params = {
        key: torch.from_numpy(candidates[key]).to(c.device)
        for key in ("frequency", "detection_sd", "rates", "training_sd", "intercept")
    }
    if "detection_rates" in candidates:
        params["detection_rates"] = torch.from_numpy(candidates["detection_rates"]).to(
            c.device
        )
    target_cfg = RepresentationConfig(
        library_normalize=True, log1p=True, variance_scale=False
    )
    target_train, target_sd = transform_expression(c, l, target_cfg)
    target_dev, _ = transform_expression(d, dl, target_cfg, training_sd=target_sd)
    train = representation(c, l, params, mechanism)
    development = representation(d, dl, params, mechanism)
    linear_cfg = RepresentationConfig(
        library_normalize=True, log1p=False, variance_scale=True
    )
    z, _ = transform_expression(c, l, linear_cfg, training_sd=params["training_sd"])
    dz, _ = transform_expression(d, dl, linear_cfg, training_sd=params["training_sd"])
    train_mass = mass_summary(train, z)
    development_mass = mass_summary(development, dz)
    if train_mass != json.loads(str(candidates["mass_json"].item())):
        raise ValueError("Training transformation replay differs")
    target = np.ascontiguousarray(target_dev.cpu().numpy())
    predictions = {"target": target, "cell_ids": dev_cells, "gene_ids": genes}
    report: dict[str, object] = {}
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
                f"{mechanism}/{policy}/{name}: common-target fidelity verified.",
                flush=True,
            )
        report[policy] = populations
    with context.outputs["predictions"].open("wb") as stream:
        np.savez(stream, **predictions)
    context.outputs["fidelity"].write_text(
        json.dumps(
            {
                "mechanism": mechanism,
                "candidate_sha256": digest,
                "consensus_sha256": consensus_digest,
                "decoder_ridge": RIDGE,
                "train_mass": train_mass,
                "development_mass": development_mass,
                "report": report,
            }
        )
    )
