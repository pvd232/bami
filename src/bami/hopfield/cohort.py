"""Align cell barcodes, split identities, raw control features and log outcomes."""

import json
from contextlib import ExitStack
from hashlib import sha256

import h5py
import numpy as np
from viper.config import BuildConfig
from viper.stages import StageContext, build

from bami.data.fast_h5ad import FastH5ADLoader


def unique(keys):
    """Build an order-preserving index and reject ambiguous identities."""
    index = {key: i for i, key in enumerate(keys)}
    if len(index) != len(keys):
        raise ValueError("duplicate axis identity")
    return index


def membership(raw_ids, qc_ids, labels, catalog, splits):
    """Return original row indices and population codes in P0 then P1 order.

    Code zero denotes a QC donor. Positive codes index FIT followed by TUNE,
    starting at one. HOLD never receives a population code.
    """
    original = unique(raw_ids)
    qc = unique(qc_ids)
    if not qc.keys() <= original.keys() or len(labels) != len(raw_ids):
        raise ValueError("invalid QC selection")
    symbols = [r["perturbation_symbol"] for r in catalog]
    ids = [r["hgnc_id"] for r in catalog]
    ordered = splits["fit"] + splits["tune"]
    if unique(ordered + splits["hold"]).keys() != unique(ids).keys() or unique(
        symbols
    ).keys() != set(labels) - {"non-targeting"}:
        raise ValueError("partition coverage differs from atlas")
    population = {gene: i + 1 for i, gene in enumerate(ordered)}
    by_symbol = {s: population.get(g, -1) for s, g in zip(symbols, ids, strict=True)}
    by_symbol["non-targeting"] = 0
    codes = np.array([by_symbol[s] for s in labels], np.int32)
    kept = np.isin(raw_ids, qc_ids)
    first = np.flatnonzero(kept & (codes >= 0))
    restored = np.flatnonzero(~kept & (codes > 0))
    rows = np.concatenate([first, restored])
    if np.unique(codes[rows]).size != len(ordered) + 1:
        raise ValueError("empty donor or treatment population")
    return rows, codes[rows], len(first), ordered


def partitions(source: bytes, catalog: list[dict[str, str]]) -> dict[str, list[str]]:
    """Reproduce the saved HGNC assignments byte for byte from RICO symbols."""
    if (
        sha256(source).hexdigest()
        != "e8ae9a66809fedef05348d29d56529c7887f9b2769185a1c2e944984f7e7b5dc"
    ):
        raise ValueError("unexpected RICO partition source")
    split = json.loads(source)["partitions"]
    ids = {row["perturbation_symbol"]: row["hgnc_id"] for row in catalog}
    result = {k: [ids[s] for s in split[k]] for k in ("fit", "tune", "hold")}
    recorded = (json.dumps(result, indent=2) + "\n").encode()
    if (
        sha256(recorded).hexdigest()
        != "efaae8ef11526d3906ba48546def9a4316537624166a2bb77ca2f4e139fcc07d"
    ):
        raise ValueError("partition differs from the original BAMI run")
    return result


@build(config=BuildConfig)
def prepare(context: StageContext[BuildConfig]) -> None:
    """Read each selected library once. Keep both feature axes explicit.

    The slim atlas supplies QC membership and original normalized response
    values. Only restored cells need log1p normalization from raw counts.
    The full raw library supplies the offset for every control transform.
    """

    def record(name):
        return json.loads(context.input_file(name).read_text())

    catalog, panel = map(record, ("gene_catalog", "response_panel"))
    splits = partitions(
        context.input_file("rico_partition_source").read_bytes(), catalog
    )
    if tuple(len(splits[k]) for k in ("fit", "tune", "hold")) != (1703, 82, 272):
        raise ValueError("unexpected gene split sizes")
    with ExitStack() as stack:

        def stream(name):
            return stack.enter_context(context.input_file(name).open())

        raw, slim = [
            stack.enter_context(FastH5ADLoader(stream(name)))
            for name in ("atlas", "slim_atlas")
        ]
        labels = raw.read_obs_column("gene")
        rows, codes, n0, genes = membership(
            raw.obs_names, slim.obs_names, labels, catalog, splits
        )
        slim_index = unique(slim.obs_names)
        saved = np.array([slim_index[b] for b in raw.obs_names[rows[:n0]]])
        np.testing.assert_array_equal(
            slim.read_obs_column("gene")[saved], labels[rows[:n0]]
        )
        np.testing.assert_array_equal(slim.var_names, raw.var_names)
        cols = np.asarray(panel["gene_columns"])
        if len(unique(cols)) != 5000 or cols.min() < 0:
            raise ValueError("invalid response panel")
        np.testing.assert_array_equal(raw.var_names[cols], panel["gene_ids"])
        with np.load(stream("candidates")) as fit:
            control = fit["gene_ids"]
        lookup = unique(raw.var_names)
        if len(unique(control)) != 2000:
            raise ValueError("unexpected control panel")
        features = [lookup[g] for g in control]
        out = stack.enter_context(h5py.File(context.outputs["cohort"], "w"))
        out.attrs.update(
            first_pass=n0,
            restored=len(rows) - n0,
            fit=len(splits["fit"]),
            donors=int((codes == 0).sum()),
            fit_cells=int(((codes > 0) & (codes <= len(splits["fit"]))).sum()),
            tune_cells=int((codes > len(splits["fit"])).sum()),
        )
        out["barcode"] = raw.obs_names[rows].astype("S")
        out["population"] = codes
        out["genes"] = np.asarray(genes, dtype="S")
        out["control_genes"] = control.astype("S")
        out["response_genes"] = raw.var_names[cols].astype("S")
        with np.load(stream("annotation_matrix")) as a:
            matrix = a["matrix"]
            index = unique(a["hgnc_ids"])
            if (
                matrix.shape != (2057, 6766)
                or matrix.dtype != np.bool_
                or matrix.sum() != 62177
                or (~matrix.any(1)).sum() != 5
                or index.keys() != {r["hgnc_id"] for r in catalog}
                or len(unique(a["annotation_ids"])) != 6766
                or tuple(
                    np.count_nonzero(a["annotation_families"] == kind)
                    for kind in ("hgnc_group", "go_mf", "go_bp", "go_cc", "keyword")
                )
                != (676, 1279, 3372, 977, 462)
            ):
                raise ValueError("unexpected annotation inventory")
            out["prior"] = matrix[[index[g] for g in genes]]
            out["annotation_ids"] = np.char.encode(a["annotation_ids"], "utf-8")
        counts = out.create_dataset("counts", (len(rows), len(features)), "f4")
        libraries = out.create_dataset("library", (len(rows),), "f8")
        response = out.create_dataset("response", (len(rows), len(cols)), "f4")
        for start, stop in ((0, n0), (n0, len(rows))):
            for i in range(start, stop, 512):
                sl = slice(i, min(stop, i + 512))
                c = raw.read_X_rows_cols(row_idx=rows[sl])
                library = c.sum(1, dtype=float)
                if (
                    (c < 0).any()
                    or not np.isfinite(library).all()
                    or (library <= 0).any()
                ):
                    raise ValueError("invalid raw library")
                counts[sl], libraries[sl] = c[:, features], library
                y = (
                    slim.read_X_rows_cols(row_idx=saved[sl], col_idx=cols)
                    if i < n0
                    else np.log1p(c[:, cols] * (10000 / library[:, None]).astype("f4"))
                )
                if not np.isfinite(y).all() or (y < 0).any():
                    raise ValueError("invalid log response")
                response[sl] = y
