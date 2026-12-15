"""Time repeated all-pairs cosine for a preloaded, immutable control fit.

This experiment measures amortization of one full lookup per worker. It omits
the production delivery and evidence path. Compare each trial's last sweep to
the scalar reference as raw float64 words. Use one BLAS thread for all paths.
"""

import json
from argparse import ArgumentParser
from io import BytesIO
from itertools import combinations
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np
from bami.programs import load_gene_program_bank
from viper._entity_probe import Probe
from viper._entity_resolution import EntitySource, EntityWorker
from viper._file_identity import identify_path
from viper.artifact_values import FileObject
from viper.authoring import _freeze_output
from viper.outputs import EntitySpec, output
from viper.references import FileIdentity
from viper.roles import DataRole

RUN = "01M9T4BSFRVMK5YZMV0935DDT6"
FIT = FileIdentity(
    bytes=4863170,
    sha256="04a3cd33a7e4d409ed10d66f0ad3925ede0381767a97bf8a5aea0205673b5acf",
)


def prepare(rows):
    """Keep a private float64 header over immutable bytes."""
    x = np.ascontiguousarray(rows, dtype="<f8")
    return np.frombuffer(x.tobytes(), dtype="<f8").reshape(x.shape)


def cosine(a, b):
    """Compute the scalar reference on two nonzero saved rows."""
    x, y = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    return float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y)))


def batch(x, ij):
    """Use a batch of inner products and extract the upper triangle in order."""
    dots = np.matmul(x[:, None, None, :], x[None, :, :, None])[..., 0, 0]
    norms = np.sqrt(np.diag(dots))
    scale = norms[:, None] * norms[None, :]
    return np.divide(dots, scale, out=np.full_like(dots, np.nan), where=scale != 0)[ij]


def main():
    """Measure the same 171 pairs under three execution policies."""
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="BAMI project root")
    parser.add_argument("artifact", type=Path, help="Original control_programs.npz")
    parser.add_argument(
        "checker", type=Path, help="Local build of the VIPER Lean probe"
    )
    args = parser.parse_args()
    root = args.root.resolve()
    raw = args.artifact.read_bytes()
    if FileIdentity.from_bytes(raw) != FIT:
        raise ValueError("Unexpected fit identity")
    file = FileObject(FIT, lambda: BytesIO(raw))
    entity = EntitySpec(
        bank_type="GeneProgramBank",
        value_type="GeneProgram",
        key_field="retained_cluster_ids",
        shared_field="gene_ids",
        row_field="programs",
    )
    spec = _freeze_output(
        root,
        f"experiments/bami_preparation/runs/baseline/{RUN}",
        "fit_control_programs",
        "control_programs",
        output(
            relative_path="control_programs.npz",
            data_role=DataRole.TRAIN,
            loader=load_gene_program_bank,
            entity=entity,
        ),
    )
    source = EntitySource(
        run=RUN,
        attempt=1,
        stage="fit_control_programs",
        output="control_programs",
        identity=FIT,
        declaration=spec,
    )
    expected = EntitySource.model_validate_json(source.model_dump_json())
    # This is a local benchmark. The approved production worker must supply
    # the independent plan, checker pin and call bindings.
    probe = Probe(args.checker, identify_path(args.checker)[0])
    with np.load(BytesIO(raw)) as archive:
        ids = archive["retained_cluster_ids"].tolist()
        weights = archive["programs"]
    positions = {key: i for i, key in enumerate(ids)}
    if len(positions) != 19 or weights.shape != (19, 2000):
        raise ValueError("Unexpected dimensions or duplicate keys")
    pairs = list(combinations(ids, 2))
    request = tuple((f"entry_{i}", k) for i, k in enumerate(ids))
    ij = np.triu_indices(len(ids), 1)

    def scalar():
        """Repeat the two casts and two norm computations for each pair."""
        return np.array(
            [cosine(weights[positions[i]], weights[positions[j]]) for i, j in pairs]
        )

    def certified():
        """Pay for a fresh worker, complete checked coverage and preparation."""
        lookup = EntityWorker(root, probe).collect(source, file, expected, request)
        return prepare([lookup(i).weights for i in ids])

    reference = scalar()
    if not np.isfinite(reference).all() or len(reference) != 171:
        raise ValueError("Expected 171 defined comparisons")
    if batch(certified(), ij).tobytes() != reference.tobytes():
        raise ValueError("Warmup produced different bits")

    def sweep(method, n):
        """Time initialization and n computations, excluding reference comparison."""
        start = perf_counter()
        if method == "scalar":
            for _ in range(n):
                out = scalar()
        else:
            x = certified() if method == "certify_once" else prepare(weights)
            for _ in range(n):
                out = batch(x, ij)
        elapsed = (perf_counter() - start) * 1000
        if out.tobytes() != reference.tobytes():
            raise ValueError("Different output bits")
        return elapsed

    methods = ["scalar", "certify_once", "same_numpy"]
    results = {}
    for n in [1, 1000]:
        times = {m: [] for m in methods}
        for i in range(5):
            for m in methods[i % 3 :] + methods[: i % 3]:
                times[m].append(sweep(m, n))
        med = {m: round(median(t), 4) for m, t in times.items()}
        results[n] = {"median_ms": med, "samples_ms": times}
    print(
        json.dumps(
            {"numpy": np.__version__, "sha256": FIT.sha256, "results": results},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
