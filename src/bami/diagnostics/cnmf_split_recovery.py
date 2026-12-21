"""CNMF-01 independent restart-half recovery, one durable run per split."""

import json
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from random import Random
from time import perf_counter

import numpy as np
import torch
from scipy.optimize import linear_sum_assignment
from sklearn.cluster import kmeans_plusplus
from viper.config import BuildConfig, DiagnosticConfig
from viper.stages import StageContext, build, diagnostic

from bami.diagnostics.candidate_density import density_scores, retain_density
from bami.diagnostics.cnmf_density import CANDIDATE_SHA256
from bami.diagnostics.cnmf_filter_consensus import CONDITIONS
from bami.diagnostics.cnmf_filter_scores import cosine_endpoint_mean
from bami.diagnostics.consensus_matching import enclosure_matrix, integer_rows, verify_assignment
from bami.diagnostics.consensus_recovery import restart_partitions
from bami.diagnostics.exact_kmeans import certify_kmeans_batch, exact_kmeans

# Fixed before the first split is evaluated. Use the same split indices for all arms.
SCREEN_INDICES = tuple(Random(9).sample(range(462), 32))
THRESHOLDS = {"primary": Fraction("0.7214"), "aggressive": Fraction("0.6421"),
              "conservative": Fraction("0.7833")}


class SplitConfig(BuildConfig):
    """Index into the prespecified 32-split development screen."""
    screen_index: int


@build(config=SplitConfig)
def fit_split(context: StageContext[SplitConfig]) -> None:
    """Fit both disjoint halves independently, retaining every K-means start."""
    index = context.config.screen_index
    if not 0 <= index < len(SCREEN_INDICES):
        raise ValueError("Invalid screen index")
    left, right = list(restart_partitions())[SCREEN_INDICES[index]]
    with context.input_file("candidates").open() as stream:
        raw = stream.read()
    if sha256(raw).hexdigest() != CANDIDATE_SHA256:
        raise ValueError("Candidate bank identity differs")
    with np.load(BytesIO(raw), allow_pickle=False) as a:
        h = a["programs"]
        genes = a["gene_ids"]
        seed = int(a["seed"].item())
    if h.shape != (12,30,2000) or h.dtype.str != "<f4":
        raise ValueError("Unexpected candidate shape")
    verifier_root = Path(__file__).resolve().parents[3] / "lean/.lake/build/bin"
    payload: dict[str, object] = {
        "candidate_sha256": CANDIDATE_SHA256, "screen_indices": np.asarray(SCREEN_INDICES),
        "screen_index": index, "left_restarts": np.asarray(left), "right_restarts": np.asarray(right),
        "gene_ids": genes, "seed":seed,
        "density_checker_sha256":sha256((verifier_root/"candidateDensity").read_bytes()).hexdigest(),
        "kmeans_checker_sha256":sha256((verifier_root/"exactKMeans").read_bytes()).hexdigest(),
    }
    started = perf_counter()
    for side, restarts in (("left",left),("right",right)):
        split = np.ascontiguousarray(h[list(restarts)])
        original_ids = np.asarray([r*30+k for r in restarts for k in range(30)],dtype=np.int32)
        # For R=6, floor(0.3R)=1; never consult any candidate in the other half.
        density = density_scores(split, 1, device="cuda", verifier=verifier_root/"candidateDensity")
        payload[f"{side}_density"] = json.dumps([{"candidate":int(original_ids[row.candidate]),
            "lower": str(row.density.lower),"upper":str(row.density.upper),
            "neighbors":[[int(original_ids[n.index]),str(n.squared_units)] for n in row.neighbors]}
            for row in density],separators=(",",":"))
        for c in CONDITIONS:
            mask = np.asarray([i for i,row in enumerate(density) if c == "unfiltered" or retain_density(row.density,THRESHOLDS[c])],dtype=np.int32)
            if len(mask) < 30:
                raise ValueError(f"Insufficient candidates in {side}/{c}")
            candidates = np.ascontiguousarray(split.reshape(180,2000)[mask])
            gpu = torch.from_numpy(candidates).to("cuda")
            rng = np.random.RandomState(seed)
            centers, labels, initials, results, iterations = [], [], [], [], []
            for start in range(10):
                initial, initial_ids = kmeans_plusplus(candidates,n_clusters=30,random_state=rng)
                result = exact_kmeans(gpu,torch.from_numpy(initial).to("cuda"),max_iterations=300)
                results.append(result)
                centers.append(result.centers.cpu().numpy())
                labels.append(result.labels.cpu().numpy().astype(np.int32))
                initials.append(original_ids[mask[initial_ids]])
                iterations.append(result.iterations)
            inertias = certify_kmeans_batch(gpu, results, verifier=verifier_root/"exactKMeans")
            best = min(range(10),key=inertias.__getitem__)
            key = f"{side}_{c}"
            assignment = np.full(180,-1,dtype=np.int32)
            assignment[mask] = labels[best]
            coverage = (assignment.reshape(6,30,1) == np.arange(30)).any(axis=1).sum(axis=0)
            if np.any(coverage == 0):
                raise ValueError("Empty cluster")
            payload.update({f"{key}_ids":original_ids[mask],f"{key}_labels":assignment.reshape(6,30),
                f"{key}_counts":coverage,f"{key}_initial_ids":np.stack(initials),
                f"{key}_start_labels":np.stack(labels),f"{key}_start_centers":np.stack(centers),
                f"{key}_inertias":np.asarray([str(i) for i in inertias]),f"{key}_iterations":np.asarray(iterations),
                f"{key}_best":best})
            print(f"Split {index+1}/32 • {side}/{c}: {len(mask)}/180 candidates, {(10*coverage>=42).sum()}/30 covered, 10 verified starts; {perf_counter()-started:.1f}s elapsed.",flush=True)
    payload["fit_elapsed_seconds"] = perf_counter()-started
    with context.outputs["fits"].open("wb") as stream:
        np.savez_compressed(stream,**payload)


@diagnostic(config=DiagnosticConfig)
def measure_split(context: StageContext[DiagnosticConfig]) -> None:
    """Compute maximum one-to-one true cosine recovery with unmatched zero credit."""
    with context.input_file("fits").open() as stream:
        raw = stream.read()
    report = {"fit_sha256":sha256(raw).hexdigest(),"arms":{}}
    with np.load(BytesIO(raw),allow_pickle=False) as a:
        index = int(a["screen_index"].item())
        left,right = list(restart_partitions())[SCREEN_INDICES[index]]
        if not np.array_equal(a["left_restarts"],left) or not np.array_equal(a["right_restarts"],right):
            raise ValueError("Split inventory mismatch")
        report.update({"screen_index":index,"partition_index":SCREEN_INDICES[index],
            "left":list(left),"right":list(right),"fit_elapsed_seconds":float(a["fit_elapsed_seconds"].item())})
        for c in CONDITIONS:
            report["arms"][c] = {}
            for coverage in ("all","covered"):
                sides = []
                for side in ("left","right"):
                    prefix = f"{side}_{c}"
                    labels = a[f"{prefix}_labels"]
                    counts = (labels[:,:,None] == np.arange(30)).any(axis=1).sum(axis=0)
                    if not np.array_equal(counts,a[f"{prefix}_counts"]):
                        raise ValueError("Coverage mismatch")
                    ids = np.arange(30) if coverage == "all" else np.flatnonzero(10*counts>=42)
                    if not len(ids):
                        raise ValueError("Undefined recovery: empty retained half")
                    centers = a[f"{prefix}_start_centers"][int(a[f"{prefix}_best"].item())][ids]
                    sides.append((ids,list(integer_rows(centers))))
                (li,l),(ri,r) = sides
                bounds = enclosure_matrix(l,r)
                proposal = np.asarray([[float(v.lower) for v in row] for row in bounds])
                rows,cols = linear_sum_assignment(proposal,maximize=True)
                pairs = list(zip(rows.tolist(),cols.tolist(),strict=True))
                verify_assignment(bounds,pairs)
                lo = sum((bounds[i][j].lower for i,j in pairs),Fraction())
                hi = sum((bounds[i][j].upper for i,j in pairs),Fraction())
                metrics = {}
                for name,n in (("recovery",max(len(l),len(r))),("matched",len(pairs))):
                    lower = context.evaluate(cosine_endpoint_mean,lo,Fraction(n),require_certified=True)
                    upper = context.evaluate(cosine_endpoint_mean,hi,Fraction(n),require_certified=True)
                    metrics[name] = {"lower":str(lower.exact("value")),"upper":str(upper.exact("value")),
                        "value":float(lower.exact("value")),"denominator":n}
                report["arms"][c][coverage] = {"left_ids":li.tolist(),"right_ids":ri.tolist(),
                    "matches":[[int(li[i]),int(ri[j])] for i,j in pairs],
                    "unmatched":abs(len(l)-len(r)),**metrics,
                    "matrix":[[[str(v.lower),str(v.upper)] for v in row] for row in bounds]}
            print(f"{c}: checked optimal matches for both coverage policies.",flush=True)
    context.outputs["recovery"].write_text(json.dumps(report,separators=(",",":")))
