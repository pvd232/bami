"""Compare Linear Double inputs on one shared training split.

From the repository root run
python -c 'from experiments.linear_double_invariance.check import prepare, run; run(prepare())'.
Pass a saved download_k562 run to prepare(atlas_run) to reuse its atlas.
Pass a saved preparation to run(preparation) to skip preprocessing.
"""

import json
from fractions import Fraction
from hashlib import sha256

import numpy as np
import torch
from viper import artifact, execution
from viper.authoring import experiment, plan, replicate, stage, variant
from viper.metrics import metric
from viper.runtime import CUDAComputeSpec
from viper.stages import StageContext, build
from viper.storage import publication_status

from bami.data.atlas import K562_DOWNLOAD
from bami.data.cnmf_representation import RepresentationConfig, read_expression, transform_expression
from bami.data.control_candidates import CandidateConfig, linear_residuals
from bami.data.control_programs import _regress_control_expression
from bami.pipeline import control_stages, immediate_early_genes, training_file
from bami.proofs import PopulationRate
from experiments.linear_double_invariance.nuisance import prepare_nuisance


@metric(specification=PopulationRate.rate)
def mismatch_rate(kept: Fraction, total: Fraction) -> Fraction:
    """Fraction of compared binary32 words with different bits."""
    return kept / total


def exact_means(matrix: np.ndarray) -> list[Fraction]:
    """Sum the decoded binary32 entries of each column in units of 2^-149."""
    n, p = matrix.shape
    if matrix.dtype != np.float32 or not 0 < n < 2**29 or not np.isfinite(matrix).all():
        raise ValueError("Expected a bounded, finite binary32 matrix")
    words = np.ascontiguousarray(matrix).view(np.uint32)
    e = (words >> 23) & 255
    m = (words & 0x7fffff) | ((e > 0).astype(np.uint32) << 23)
    # Every partial sum within one (exponent, gene) bin is an integer below
    # 2^53 in magnitude. The binary64 accumulator therefore sums exactly.
    bins = np.bincount(
        (e * p + np.arange(p)).ravel(),
        weights=np.where(words >> 31, -m.astype(np.int64), m).ravel(),
        minlength=255 * p,
    ).reshape(255, p)
    return [
        Fraction(sum(int(v) << max(k - 1, 0) for k, v in enumerate(col) if v), n << 149)
        for col in bins.T
    ]


def rational(x):
    return Fraction.from_float(float(x))


def nearest(x: Fraction) -> np.float32:
    """Check both binary32 midpoints exactly, including ties to even."""
    y = np.float32(float(x))
    lo, hi = (np.nextafter(y, np.float32(t)) for t in (-np.inf, np.inf))
    return min((lo, y, hi), key=lambda z: (abs(rational(z) - x), int(z.view(np.uint32)) & 1))


def encode(r):
    return torch.cat((r.clamp_min(0), 2 * (-r).clamp_min(0)), dim=1)


def digest(matrix):
    return sha256(matrix.contiguous().cpu().numpy().tobytes()).hexdigest()


@build(config=CandidateConfig)
def compare(context: StageContext[CandidateConfig]) -> None:
    """Hold cell order, genes, scaling and the two-channel encoding fixed."""
    counts, libs, cells, genes = read_expression(context, "train")
    with context.input_file("train_nuisance").open() as stream, np.load(stream) as data:
        if not np.array_equal(cells, data["cell_ids"]) or not np.array_equal(genes, data["gene_ids"]):
            raise ValueError("Historical nuisance axes differ from training")
        q = data["standardized"]
        if q.shape != (len(cells), 2) or q.dtype != np.float32:
            raise ValueError("Expected two binary32 covariates per training cell")
    cfg = RepresentationConfig(library_normalize=True, log1p=False, variance_scale=True)
    z, _ = transform_expression(counts, libs, cfg)
    _, fit = _regress_control_expression(z, torch.from_numpy(q).to(z.device))
    baseline = z - fit[0]
    beta = fit.cpu().numpy()
    if len(genes) != 2000 or not torch.isfinite(fit).all() or not torch.isfinite(baseline).all():
        raise ValueError("Invalid training panel or regression")

    # Evaluate the signed terms in Bami.LinearDouble.candidate_gap on stored values.
    means = exact_means(z.cpu().numpy())
    u, v = exact_means(q)
    center, normal = [], []
    for mean, column in zip(means, beta.T, strict=True):
        a, b, c = map(rational, column)
        center.append(-(b*u + c*v))
        normal.append(-(mean - a - b*u - c*v))
    ref = np.array([nearest(m) for m in means])
    production, saved = linear_residuals(counts, libs)
    reference = torch.from_numpy(ref).to(z.device)
    if saved["intercept"].tobytes() != ref.tobytes() or digest(production) != digest(z - reference):
        raise ValueError("Production centering differs from the independent rational mean")
    candidates = {
        "torch32": z.mean(dim=0),
        "torch64_to_32": z.double().mean(dim=0).float(),
        "exact_to_32": reference,
    }
    expected = encode(baseline)
    report = dict(cells=len(cells), genes=len(genes), words=expected.numel(),
                  baseline=digest(expected), covariate_means=[str(u), str(v)],
                  max_centering=float(max(map(abs, center))), max_normal=float(max(map(abs, normal))),
                  arms={})
    records = dict(gene_ids=genes, cell_ids=cells, coefficients=beta,
                   means=list(map(str, means)), centering=list(map(str, center)),
                   normal=list(map(str, normal)))
    for name, mu in candidates.items():
        values = mu.cpu().numpy()
        if not np.isfinite(values).all() or min(values.min(), beta[0].min()) <= 0:
            raise ValueError("Positive finite intercepts required for unsigned ULP distance")
        errors = [rational(x) - m for x, m in zip(values, means, strict=True)]
        for j, error in enumerate(errors):
            if rational(beta[0, j]) - rational(values[j]) != center[j] + normal[j] - error:
                raise ValueError(f"Signed identity failed for {genes[j]}")
        records[name] = values
        records[name + "_error"] = list(map(str, errors))
        residual = z - mu
        actual = encode(residual)
        different = actual.view(torch.int32) != expected.view(torch.int32)
        changed = int(different.sum().item())
        rate = context.evaluate(mismatch_rate, changed, expected.numel(), require_certified=True)
        distance = abs(beta[0].view(np.uint32).astype(np.int64) - values.view(np.uint32))
        delta = actual.double() - expected.double()
        report["arms"][name] = dict(
            changed=changed, metric=rate.ref.digest, encoded=digest(actual),
            intercepts=int(np.count_nonzero(distance)), max_ulp=int(distance.max()),
            differs_from_correct_rounding=int(np.count_nonzero(values != ref)),
            sign_changes=int((residual.sign() != baseline.sign()).sum().item()),
            numeric_changes=int((actual != expected).sum().item()),
            max_absolute=delta.abs().max().item(),
            relative_l2=(delta.norm() / expected.double().norm()).item(),
        )
    with context.outputs["terms"].open("wb") as stream:
        np.savez(stream, **records)
    summary = json.dumps(report, sort_keys=True, indent=2)
    context.outputs["comparison"].write_text(summary)
    print(summary, flush=True)


def published(job):
    result = execution.run(job)
    print(result.run_id, result.path, flush=True)
    status = publication_status(result.publication_path, wait=True)
    if status.status != "complete":
        raise RuntimeError(status.error)
    return str(result.path)


def prepare(atlas_run: str | None = None):
    """Bind all three readers to one VIPER producer for the K562 atlas."""
    if atlas_run is None:
        source = (K562_DOWNLOAD,)
        atlas = K562_DOWNLOAD.outputs["atlas"]
    else:
        source = ()
        atlas = artifact(atlas_run, "atlas", stage="download_k562")
    qc, controls = control_stages(atlas)
    train = controls.outputs["train"]
    nuisance = stage(
        prepare_nuisance, stage_id="prepare_nuisance",
        inputs=(atlas, train, immediate_early_genes),
        outputs={"train_nuisance": training_file("train_nuisance.npz")},
    )
    study = experiment(
        experiment_id="linear_double_preparation",
        variants=(variant("shared", stages=(*source, qc, controls, nuisance), estimator=train),),
        replicates=(replicate(seed=9),),
    )
    return published(plan(experiment=study, framework="numpy"))


def run(preparation):
    """Compare each candidate against the original CUDA transform before NMF."""
    check = stage(
        compare, stage_id="compare",
        config=CandidateConfig(treatment="linear_double", seed=9, n_restarts=12,
                               n_programs=30, max_iterations=500, program_regularization=0.0,
                               cell_weight_regularization=0.0),
        inputs=(artifact(preparation, "train", stage="prepare_cnmf_expression"),
                artifact(preparation, "train_nuisance", stage="prepare_nuisance")),
        outputs={"comparison": training_file("comparison.json"), "terms": training_file("terms.npz")},
        computations=(mismatch_rate,), reuse="never",
    )
    study = experiment(
        experiment_id="linear_double_invariance",
        variants=(variant("paired", stages=(check,), estimator=check.outputs["comparison"]),),
        replicates=(replicate(seed=9),),
    )
    return published(plan(experiment=study, framework="torch", reproducibility="reproducible",
                          compute=CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1)))
