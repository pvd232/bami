"""Paired density screen on four fixed partitions of the twelve restarts.

One VIPER stage per representation preserves full-bank consensus and all
eight half-bank fits. Every half selects candidates using only its own rows.
"""

import json
from fractions import Fraction
from hashlib import file_digest
from time import monotonic

import numpy as np
from viper import artifact
from viper.authoring import stage
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.control_candidates import signed_feature_axis
from bami.data.control_consensus import THRESHOLD, VERIFIERS, cluster_selected
from bami.diagnostics.candidate_density import density_scores, retain_density
from bami.diagnostics.cnmf_split_recovery import SCREEN_INDICES
from bami.diagnostics.consensus_recovery import restart_partitions
from bami.pipeline import training_file
from experiments.cnmf04.banks import COUNTS, LINEAR, launch

ARMS = ("linear_double", *COUNTS)
POLICIES = ("all", "rank90", "historical")
MEAN_SHA = "d783f05bf583fe1e74a5f8364067adab1dee23213cf89523d68bc37a08ad7523"
SPLITS = (237, 313, 191, 136)


class BankConfig(BuildConfig):
    treatment: str


def partitions():
    """Use the first four registered pairs in the original 462-partition inventory."""
    if SCREEN_INDICES[:4] != SPLITS:
        raise ValueError("Split order changed")
    pairs = list(restart_partitions())
    yield "full", tuple(range(12))
    for index in SPLITS:
        for side, ids in zip(("L", "R"), pairs[index], strict=True):
            yield f"s{index}{side}", ids


def select(rows):
    """Rank by exact neighbor distance in halves and verified intervals in full banks."""
    n = len(rows)
    m = 9 * n // 10
    bounds = [r.density for r in rows]
    historical = [i for i, v in enumerate(bounds) if retain_density(v, THRESHOLD)]
    if n == 180:
        # Exact squared distances avoid rounding ties. Original ID breaks exact ties.
        order = sorted(range(n), key=lambda i: (rows[i].neighbors[0].squared_units, i))
        ranked = sorted(order[:m])
        cutoff = None
    else:
        # Give the independent mask checker a rational separator for this bank.
        hi = sorted(v.upper for v in bounds)[m-1]
        lo = sorted(v.lower for v in bounds)[m]
        if not hi < lo:
            raise ArithmeticError("Unresolved full-bank rank boundary")
        cutoff = (hi + lo) / 2
        ranked = [i for i, v in enumerate(bounds) if retain_density(v, cutoff)]
    if len(ranked) != m:
        raise ArithmeticError("Invalid rank inventory")
    return (range(n), ranked, historical), cutoff


@build(config=BankConfig)
def screen(context: StageContext[BankConfig]) -> None:
    """Preserve density witnesses, ordered starts, final assignments and exact inertia."""
    arm = context.config.treatment
    with context.input_file("candidates").open() as f:
        digest = file_digest(f, "sha256").hexdigest()
        f.seek(0)
        with np.load(f, allow_pickle=False) as a:
            programs, genes, cells = a["programs"], a["gene_ids"], a["cell_ids"]
            if str(a["treatment"]) != arm or int(a["seed"]) != 9:
                raise ValueError("Candidate treatment or seed differs")
            if arm != "poisson_clip" and not np.array_equal(a["feature_ids"], signed_feature_axis(genes)):
                raise ValueError("Signed feature order differs")
    if arm == "linear_double" and digest != MEAN_SHA:
        raise ValueError("Incorrect Linear Double baseline")
    if programs.shape != (12, 30, 2000 if arm == "poisson_clip" else 4000):
        raise ValueError("Invalid candidate bank")
    if len(cells) != 8369 or len(genes) != 2000:
        raise ValueError("Unexpected training axes")
    out = dict(arm=arm, candidate_sha256=digest, gene_ids=genes, cell_ids=cells, programs=programs)
    for name in ("candidateDensity", "exactKMeans"):
        with (VERIFIERS / name).open("rb") as f:
            out[name] = file_digest(f, "sha256").hexdigest()
    start = monotonic()
    for key, ids in partitions():
        x = np.ascontiguousarray(programs[list(ids)])
        rows = density_scores(x, 3 if key == "full" else 1, device="cuda",
                              verifier=VERIFIERS / "candidateDensity")
        masks, cutoff = select(rows)
        out[key + "_restarts"] = ids
        out[key + "_bounds"] = [[str(row.density.lower), str(row.density.upper)] for row in rows]
        out[key + "_neighbors"] = json.dumps([[(v.index, str(v.squared_units)) for v in row.neighbors] for row in rows])
        if cutoff is not None:
            out["cutoff"] = str(cutoff)
        for policy, mask in zip(POLICIES, masks, strict=True):
            fit = cluster_selected(x, np.asarray(mask, dtype=np.int32), 9)
            prefix = f"{key}_{policy}_"
            for field in ("labels", "centers", "counts", "start_labels", "start_centers", "starts", "iterations"):
                out[prefix + field] = getattr(fit, field)
            out[prefix + "inertias"] = list(map(str, fit.inertias))
            print(arm, key, policy, len(mask), "kept", round(monotonic()-start, 1), flush=True)
    with context.outputs["fits"].open("wb") as stream:
        np.savez(stream, **out)


def run(count_run):
    sources = {"linear_double": artifact(LINEAR, "mean", stage="paired_fit")}
    for arm in COUNTS:
        sources[arm] = artifact(count_run, "candidates", stage=f"fit_{arm}")
    fits = [
        stage(screen, stage_id="screen_" + name, config=BankConfig(treatment=name),
              inputs={"candidates": sources[name]}, outputs={"fits": training_file("fits.npz")},
              reuse="never", file_access="unrestricted")
        for name in ARMS
    ]
    return launch("cnmf04_consensus", fits, fits[-1].outputs["fits"])
