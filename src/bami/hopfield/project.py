"""Project the same barcode axis through each authenticated consensus decoder."""

import json
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from time import perf_counter
from typing import Literal

import h5py
import numpy as np
from pydantic import Field
from viper.config import BuildConfig
from viper.stages import StageContext, build

from .exact import BIN, propose, solver


def pinned_run(run_id: str) -> str:
    """Resolve the exact cloud revision even in an empty local catalog."""
    pins = Path(__file__).resolve().parents[3] / "config/exact_nnls_runs.json"
    uri = json.loads(pins.read_text())[run_id]
    if not uri.endswith(f"/{run_id}/resolved.yaml"):
        raise ValueError("incorrect VIPER run pin")
    return uri


@dataclass(frozen=True)
class Bank:
    """VIPER producer identities, expected bytes and retained program count."""

    fit: str
    consensus: str
    fit_digest: str
    consensus_digest: str
    programs: int


BANKS = {
    "nb10_full": Bank(
        "01MA8WGPKZFNMEQGMSZW52BZSD",
        "01MA8ZCWT502ENNBSBM60PB8KY",
        "befd3d595777dedd6003410a428ab08c572ec28fa58cfc48a20edaa9fc3cf3b5",
        "9b4f903b38ba5a7b80905a597e1bf1f0b8e2f5a655462db117aeb75c99876ab1",
        28,
    ),
    "linear_double": Bank(
        "01MA8W3G4P93G0T585KEDVDBB5",
        "01MA8WM4HZVYVMN5604FBFSWHW",
        "093930433c202fce384321a073615a5013d5a7e574a5005e19258331828abfed",
        "dde67e696f260f248ffb97840a271c1ddf328ac070ed86e2daff26b6c707a4c2",
        24,
    ),
    "poisson_clip": Bank(
        "01MA8PFAZXYN4Y50ZEPSQD6S36",
        "01MA8PG21AA8V6224TS3CCZWZE",
        "1c7cfd266a6bc3b5c65ef6d262cf5d8962898a5e4ae611b3c2c1e344dfe0ed08",
        "15146ca6de9b811b6139b43903ec656aeecce39321ddb4d447529ef215c1c94c",
        27,
    ),
}


class Arm(BuildConfig):
    """The bank fixes the transform. Device affects proposal and numerical stages."""

    name: Literal["nb10_full", "linear_double", "poisson_clip"]
    device: Literal["cpu", "cuda"]
    workers: int = Field(default=8, ge=1, le=256)


def bank(name, candidate, consensus, genes, donors):
    """Check training membership, both feature axes and exact bank lineage."""
    pin = BANKS[name]
    if (
        sha256(candidate).hexdigest() != pin.fit_digest
        or sha256(consensus).hexdigest() != pin.consensus_digest
    ):
        raise ValueError("unexpected bank digest")
    with np.load(BytesIO(candidate)) as fit, np.load(BytesIO(consensus)) as saved:
        if (
            fit["treatment"].item() != name
            or saved["candidate_sha256"].item() != pin.fit_digest
            or (donors is not None and not set(fit["cell_ids"]) <= set(donors))
        ):
            raise ValueError("bank training lineage mismatch")
        for archive in (fit, saved):
            np.testing.assert_array_equal(archive["gene_ids"], genes)
            if name != "poisson_clip":
                axis = np.concatenate(
                    [
                        np.char.add(prefix, genes)
                        for prefix in ("positive:", "negative:")
                    ]
                )
                np.testing.assert_array_equal(archive["feature_ids"], axis)
        indices = np.flatnonzero(saved["primary_counts"] >= 9)
        decoder = saved["primary_centers"][indices].T.copy()
        if decoder.shape != (
            len(genes) * (1 if name == "poisson_clip" else 2),
            pin.programs,
        ):
            raise ValueError("unexpected retained bank dimensions")
        params = {
            key: fit[key]
            for key in ("training_sd", "intercept", "rates", "poisson_rates")
            if key in fit
        }
        return decoder, indices, params


def transform(name, counts, library, params):
    """Apply frozen exposure offsets to raw counts, never the response panel."""
    exposure = library.astype(float)[:, None]
    if name == "linear_double":
        r = (
            counts
            * (10000 / exposure).astype("f4")
            / params["training_sd"].astype("f4")
            - params["intercept"]
        )
    elif name == "nb10_full":
        mu = exposure * params["rates"]
        r = (counts - mu) / np.sqrt(mu + mu**2 / 10)
    elif name == "poisson_clip":
        mu = exposure * params["poisson_rates"]
        return np.maximum((counts - mu) / np.sqrt(mu), 0).astype("f4")
    else:
        raise ValueError(name)
    r = r.astype("f4")
    return np.concatenate(
        [np.maximum(r, 0), np.maximum(-r, 0) * (2 if name == "linear_double" else 1)],
        axis=1,
    )


def project_rows(cohort, out, config, decoder, indices, params):
    """Persist exact input words and witnesses alongside accepted coordinates."""
    n = len(cohort["barcode"])
    out["barcode"] = cohort["barcode"][:]
    out["decoder"] = decoder
    out["program_indices"] = indices
    out.attrs["arm"] = config.name
    for exe in ("exact_nnls", "check_nnls"):
        out.attrs[exe] = sha256((BIN / exe).read_bytes()).hexdigest()
    values = out.create_dataset("x", (n, len(decoder)), "f4")
    h = out.create_dataset("h", (n, len(indices)), "f8")
    certificates = out.create_dataset("witness", (n,), h5py.string_dtype("ascii"))
    proposal = propose(decoder, config.device)
    stats = []
    n0 = cohort.attrs["first_pass"]
    with solver(decoder, config.workers) as solve:
        for begin, end in ((0, n0), (n0, n)):
            for i in range(begin, end, 1024):
                sl = slice(i, min(i + 1024, end))
                start = perf_counter()
                x = transform(
                    config.name, cohort["counts"][sl], cohort["library"][sl], params
                )
                transformed = perf_counter()
                approximate = proposal(x)
                proposed = perf_counter()
                checked, proof, diag = solve(x, approximate)
                writing = perf_counter()
                values[sl], h[sl], certificates[sl] = x, checked, proof
                stats.append(
                    dict(
                        start=i,
                        stop=sl.stop,
                        transform_s=transformed - start,
                        proposal_s=proposed - transformed,
                        write_s=perf_counter() - writing,
                        **diag,
                    )
                )
    for key in stats[0]:
        out[f"batches/{key}"] = np.array([s[key] for s in stats])
    out["active_count"] = (h[:] > 0).sum(1)


@build(config=Arm)
def project(context: StageContext[Arm]) -> None:
    """A failed batch aborts this VIPER stage before any downstream use."""
    with (
        context.input_file("cohort").open() as f,
        h5py.File(f, "r") as cohort,
        h5py.File(context.outputs["projection"], "w") as out,
    ):
        d, idx, params = bank(
            context.config.name,
            context.input_file("candidates").read_bytes(),
            context.input_file("consensus").read_bytes(),
            cohort["control_genes"][:].astype(str),
            cohort["barcode"][:][cohort["population"][:] == 0].astype(str),
        )
        project_rows(cohort, out, context.config, d, idx, params)
