"""Fit asymmetric retrieval on FIT and score the frozen checkpoint on TUNE."""

import json
from fractions import Fraction
from itertools import combinations
from typing import Literal

import h5py
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from viper.artifact_values import Readable
from viper.config import DiagnosticConfig, TrainConfig
from viper.metrics import metric
from viper.randomness import capture_main_process_rng
from viper.resume import (
    DataLoaderConfiguration,
    DataLoaderResumeState,
    ResumeState,
    load_resume_state,
    save_resume_state,
)
from viper.stages import StageContext, diagnostic, train

from bami.proofs import Recovery

from .project import BANKS
from .response import SEED


class Training(TrainConfig):
    """Shared full-batch training budget across all three ablations."""

    device: Literal["cpu", "cuda"]


@metric(specification=Recovery.average)
def fit_mse(score_sum: Fraction, partitions: Fraction) -> Fraction:
    """Average the supplied squared prediction errors over FIT coordinates."""
    return score_sum / partitions


@metric(specification=Recovery.average)
def tune_mean(score_sum: Fraction, partitions: Fraction) -> Fraction:
    """Average per-perturbation scores. The proof covers the final division."""
    return score_sum / partitions


def family(prior, fit_targets):
    """Construct Family64 by unit-penalty kernel ridge on standardized columns.

    The first 64 signed response components are in descending singular-value
    order. For FIT row i, the ridge leave-one-out residual is alpha_i divided
    by the corresponding inverse diagonal. This removes its direct target
    contribution, conditional on the shared FIT dictionary and feature scales.
    TUNE receives predictions from the complete FIT map.
    """
    n = len(fit_targets)
    mean = prior[:n].mean(0)
    sd = prior[:n].std(0)
    sd[sd == 0] = 1
    x = (prior - mean) / sd
    support = x[:n]
    inverse = np.linalg.solve(support @ support.T + np.eye(n), np.eye(n))
    dual = inverse @ fit_targets
    coefficients = support.T @ dual
    loo = fit_targets - dual / np.diag(inverse)[:, None]
    queries = np.vstack((loo, x[n:] @ coefficients))
    return queries.astype("f4"), {
        "prior_mean": mean,
        "prior_sd": sd,
        "family_map": coefficients,
    }


class Retrieval(nn.Module):
    """Map annotations and observed donor responses into a shared cosine space."""

    def __init__(self, width):
        super().__init__()

        def network():
            return nn.Sequential(nn.Linear(width, 384), nn.GELU(), nn.Linear(384, 128))

        self.query, self.key = network(), network()

    def forward(self, query, values, *, fit):
        q = F.normalize(self.query(query), dim=1)
        k = F.normalize(self.key(values[:, : query.shape[1]]), dim=1)
        logits = q @ k.T / 0.075
        if fit:
            logits.fill_diagonal_(-torch.inf)
        return logits.softmax(1) @ values


def optimize(prior, values, nfit, device, *, epochs=180, width=64, observe=None):
    """Train only on FIT. Return the final model, its optimizer and TUNE codes."""
    if not 1 < nfit < len(prior) or values.shape[0] != nfit or values.shape[1] < width:
        raise ValueError("invalid FIT support")
    queries, params = family(prior, values[:, :width])
    torch.manual_seed(SEED)
    net = Retrieval(width).to(device)
    q = torch.as_tensor(queries, device=device)
    memory = torch.as_tensor(values, device=device)
    opt = torch.optim.AdamW(net.parameters(), lr=2e-4, weight_decay=0.001)
    history = []
    for epoch in range(1, epochs + 1):
        opt.zero_grad(set_to_none=True)
        loss = F.mse_loss(net(q[:nfit], memory, fit=True), memory)
        loss.backward()
        opt.step()
        with torch.no_grad():
            error = net(q[:nfit], memory, fit=True) - memory
            sse = error.double().square().sum().item()
            if not np.isfinite(sse):
                raise ValueError("nonfinite FIT loss")
            if observe is not None:
                observe(sse, error.numel(), epoch)
            history.append(sse / error.numel())
    with torch.no_grad():
        prediction = net(q[nfit:], memory, fit=False).cpu().numpy()
    return net, opt, prediction, params, np.asarray(history)


def read_state(path: Readable) -> ResumeState:
    """Load the terminal AdamW and randomness state through VIPER."""
    with path.open() as stream:
        return load_resume_state(stream)


@train(config=Training)
def fit(context: StageContext[Training]) -> None:
    """Record post-update objectives, model, FIT support and fixed TUNE output."""

    def observe(sse, size, epoch):
        context.evaluate(
            fit_mse,
            Fraction(sse),
            Fraction(size),
            epoch=epoch,
            step=epoch,
            require_certified=True,
        )

    with (
        context.input_file("cohort").open() as a,
        h5py.File(a, "r") as cohort,
        context.input_file("dictionary").open() as b,
        h5py.File(b, "r") as data,
        h5py.File(context.outputs["model"], "w") as out,
    ):
        np.testing.assert_array_equal(cohort["genes"][:], data["genes"][:])
        n = int(data.attrs["fit"])
        if n != cohort.attrs["fit"]:
            raise ValueError("inconsistent FIT boundary")
        memory = data["codes"][:n]
        model, opt, pred, params, history = optimize(
            cohort["prior"][:], memory, n, context.config.device, observe=observe
        )
        for key, tensor in model.state_dict().items():
            out[f"network/{key}"] = tensor.cpu().numpy()
        for key, value in params.items():
            out[key] = value
        out["fit_ids"], out["memory"], out["history"] = (
            data["genes"][:n],
            memory,
            history,
        )
        out["annotation_ids"] = cohort["annotation_ids"][:]
        out["tune_ids"] = data["genes"][n:]
        out["prediction"] = pred @ data["decoder"][:].T + data["center"][:]
    save_resume_state(
        context.outputs["resume_state"],
        ResumeState(
            optimizer_state=opt.state_dict(),
            main_process_rng=capture_main_process_rng(
                context.numpy_generators, capture_legacy_global=True
            ),
            dataloader=DataLoaderResumeState(
                configuration=DataLoaderConfiguration(workers=0),
                state_dict={"epoch": len(history)},
            ),
        ),
    )


def scores(prediction, target):
    """Compute one correlation and one RMSE across response genes per intervention."""
    if prediction.shape != target.shape:
        raise ValueError("different response axes")
    x, y = [a - a.mean(1, keepdims=True) for a in (prediction, target)]
    scale = np.linalg.norm(x, axis=1) * np.linalg.norm(y, axis=1)
    if (scale <= 0).any() or not np.isfinite(scale).all():
        raise ValueError("undefined correlation")
    return {
        "pearson": (x * y).sum(1) / scale,
        "rmse": np.sqrt(((prediction - target) ** 2).mean(1)),
    }


@diagnostic(config=DiagnosticConfig)
def compare(context: StageContext[DiagnosticConfig]) -> None:
    """Measure TUNE on matched and common outcomes, preserving paired contrasts."""

    def summarize(x):
        result = context.evaluate(
            tune_mean,
            sum(map(Fraction, x), Fraction()),
            Fraction(len(x)),
            require_certified=True,
        )
        return {"per_gene": x.tolist(), "mean": str(result.exact("value"))}

    report = {}
    paired = {}
    for arm in BANKS:
        with (
            context.input_file(f"{arm}_model").open() as a,
            h5py.File(a, "r") as model,
            context.input_file(f"{arm}_dictionary").open() as b,
            h5py.File(b, "r") as data,
        ):
            n = int(data.attrs["fit"])
            ids = data["genes"][n:]
            np.testing.assert_array_equal(ids, model["tune_ids"][:])
            if not report:
                common = data["global"][n:]
                axis = data["response_genes"][:]
                report["tune_ids"] = ids.astype(str).tolist()
            np.testing.assert_array_equal(ids.astype(str), report["tune_ids"])
            np.testing.assert_array_equal(data["response_genes"][:], axis)
            np.testing.assert_array_equal(data["global"][n:], common)
            report[arm] = {}
            for name, target in (("matched", data["matched"][n:]), ("global", common)):
                metrics = scores(model["prediction"][:], target)
                report[arm][name] = {k: summarize(v) for k, v in metrics.items()}
                if name == "matched":
                    paired[arm] = metrics["pearson"]
    report["paired_pearson"] = {
        f"{a}_minus_{b}": summarize(paired[a] - paired[b])
        for a, b in combinations(BANKS, 2)
    }
    report["ranking"] = sorted(
        BANKS,
        key=lambda a: Fraction(report[a]["matched"]["pearson"]["mean"]),
        reverse=True,
    )
    context.outputs["comparison"].write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
