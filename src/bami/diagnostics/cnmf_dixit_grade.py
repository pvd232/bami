"""Grade frozen CNMF consensus banks against independent Dixit gene states."""

import json
from fractions import Fraction
from hashlib import sha256
from io import BytesIO

import numpy as np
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


def read_archive(context: StageContext[DiagnosticConfig], name: str, expected: str) -> dict[str, np.ndarray]:
    """Authenticate and decode a sealed artifact without pickle."""
    with context.input_file(name).open() as stream:
        raw = stream.read()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"Artifact identity mismatch: {name}")
    with np.load(BytesIO(raw), allow_pickle=False) as archive:
        return {key: archive[key] for key in archive.files}


def centered_rank_words(values: np.ndarray) -> np.ndarray:
    """Compute 2 times average tied ranks minus (gene count + 1).

    This integral representation shares the exact centered rank vector's
    direction, so integer dot/norm cosine equals Spearman correlation.
    """
    if values.ndim != 2 or not np.isfinite(values).all():
        raise ValueError("Invalid rank population")
    doubled = 2 * rankdata(values, method="average", axis=1)
    if not np.array_equal(doubled, doubled.astype(np.int64)):
        raise ArithmeticError("Rank grid violation")
    words = doubled.astype(np.int64) - (values.shape[1] + 1)
    if np.any(words.sum(axis=1) != 0) or np.any((words == 0).all(axis=1)):
        raise ValueError("Undefined centered rank vector")
    return words


def correlations(x: np.ndarray, y: np.ndarray) -> list[list[Interval]]:
    """Enclose every Spearman correlation by exact integer dot products."""
    a, b = centered_rank_words(x), centered_rank_words(y)
    n = a.shape[1]
    if b.shape[1] != n or n * n * n >= 2**63:
        raise ValueError("Integer accumulation bound or gene axis mismatch")
    # |word| <= n-1; every int64 product/sum fits under the checked bound.
    dot = a @ b.T
    norms_a, norms_b = (a*a).sum(axis=1), (b*b).sum(axis=1)
    return [[cosine(int(dot[i,j]), int(norms_a[i])*int(norms_b[j]))
             for j in range(len(b))] for i in range(len(a))]


def measured_mean(context: StageContext[DiagnosticConfig], values: list[Interval], n: int) -> dict[str, object]:
    """Certify the supplied inclusive endpoints weighted by the stated population."""
    lo = context.evaluate(cosine_endpoint_mean, sum((v.lower for v in values),Fraction()), Fraction(n),require_certified=True)
    hi = context.evaluate(cosine_endpoint_mean, sum((v.upper for v in values),Fraction()), Fraction(n),require_certified=True)
    return {"lower":str(lo.exact("value")),"upper":str(hi.exact("value")),
            "value":float(lo.exact("value")),"denominator":n,
            "lower_ref":lo.ref.digest,"upper_ref":hi.ref.digest}


def grade(context: StageContext[DiagnosticConfig], bounds: list[list[Interval]], program_ids: np.ndarray, state_ids: np.ndarray) -> dict[str, object]:
    """Use interval-dual checked one-to-one matching, including zero-credit unmatched states."""
    weights = [[Interval(max(Fraction(),v.lower),max(Fraction(),v.upper)) for v in row] for row in bounds]
    proposal = np.asarray([[float(v.lower) for v in row] for row in weights])
    i,j=linear_sum_assignment(proposal,maximize=True)
    pairs=list(zip(i.tolist(),j.tolist(),strict=True))
    verify_assignment(weights,pairs)
    matched=[weights[a][b] for a,b in pairs]
    reference_best=[Interval(max(v.lower for v in col),max(v.upper for v in col))
                    for col in zip(*weights,strict=True)]
    program_best=[Interval(max(v.lower for v in row),max(v.upper for v in row)) for row in weights]
    return {
        "reference_one_to_one":measured_mean(context,matched,len(state_ids)),
        "reference_best":measured_mean(context,reference_best,len(state_ids)),
        "program_best":measured_mean(context,program_best,len(program_ids)),
        "symmetric_one_to_one":measured_mean(context,matched,max(len(program_ids),len(state_ids))),
        "pairs":[[int(program_ids[a]),int(state_ids[b])] for a,b in pairs],
        "program_ids":program_ids.tolist(),"state_ids":state_ids.tolist(),
        "matrix":[[[str(v.lower),str(v.upper)] for v in row] for row in bounds],
    }


@diagnostic(config=DiagnosticConfig)
def grade_dixit_banks(context: StageContext[DiagnosticConfig]) -> None:
    """Compare all frozen memberships, both state resolutions and both gene signatures."""
    fits={c:read_archive(context,c,digest) for c,digest in FIT_DIGESTS.items()}
    refs={label:read_archive(context,label,info["sha256"]) for label,info in REFERENCES.items()}
    report={}
    for label,ref in refs.items():
        ref_genes=[str(g).split(".")[0] for g in ref["gene_ids"]]
        lookup={g:i for i,g in enumerate(ref_genes)}
        if len(lookup)!=len(ref_genes):
            raise ValueError("Duplicate reference gene")
        report[label]={}
        for condition,fit in fits.items():
            h,genes,labels=fit["centers"],fit["gene_ids"],fit["labels"]
            if h.shape!=(30,2000) or labels.shape!=(12,30) or len(set(genes.tolist()))!=2000:
                raise ValueError("Unexpected consensus axes")
            counts=(labels[:,:,None]==np.arange(30)).any(axis=1).sum(axis=0)
            if not np.array_equal(counts,fit["restart_counts"]):
                raise ValueError("Coverage counts disagree")
            aligned=[(i,lookup[str(g).split(".")[0]]) for i,g in enumerate(genes) if str(g).split(".")[0] in lookup]
            if len(aligned)!=1841 or len({j for _,j in aligned})!=1841:
                raise ValueError("Unexpected shared gene population")
            a,b=np.asarray(aligned).T
            report[label][condition]={}
            for policy in ("all","covered"):
                ids=np.arange(30) if policy=="all" else np.flatnonzero(10*counts>=84)
                results={}
                for signature in ("mean_z_difference","welch_t"):
                    matrix=correlations(h[ids][:,a],ref[signature][:,b])
                    results[signature]=grade(context,matrix,ids,ref["states"])
                report[label][condition][policy]=results
                print(f"{label}/{condition}/{policy}: {results['mean_z_difference']['reference_one_to_one']['value']:.6f}",flush=True)
    context.outputs["grade"].write_text(json.dumps(report,separators=(",",":")))
