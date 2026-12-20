"""Measure mitochondrial and immediate-early expression on training controls."""

from hashlib import sha256
from typing import BinaryIO

import numpy as np
from pydantic import TypeAdapter
from viper.stages import StageContext, build

from bami.data.cnmf_representation import ExpressionConfig, open_verified_atlas
from bami.data.control_nuisance import IEG
from bami.data.fast_h5ad import FastH5ADLoader

# Preserve the original immediate-early gene definition across control fits.
IEG_SHA256 = "bad8747ab6090c13eaa53175b4f43c0260d4131a2363123067696634895398bc"


def authenticate(stream: BinaryIO, digest: str) -> None:
    """Check the full content digest and rewind for the actual consumer."""
    observed = sha256()
    while chunk := stream.read(8 * 1024 * 1024):
        observed.update(chunk)
    if observed.hexdigest() != digest:
        raise ValueError("Unexpected input content")
    stream.seek(0)


def read_training_controls(
    context: StageContext[ExpressionConfig],
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Read the training artifact bound by VIPER to this preparation run.

    Its rows and digest follow the CellQC selection in this run. The earlier
    training-only QC experiment partitioned the controls before selection.
    """
    with (
        context.input_file("train").open() as stream,
        np.load(stream, allow_pickle=False) as archive,
    ):
        cells = archive["cell_ids"]
        genes = archive["gene_ids"]
        rows = archive["atlas_rows"]
        libraries = archive["library_sizes"]
    if (
        cells.ndim != 1
        or len(cells) < 2
        or rows.shape != cells.shape
        or libraries.shape != cells.shape
        or genes.shape != (2000,)
        or rows.dtype.kind not in "iu"
        or np.any(rows < 0)
        or np.any(rows[1:] <= rows[:-1])
        or len(np.unique(cells)) != len(cells)
        or len(np.unique(genes)) != 2000
        or not np.isfinite(libraries).all()
        or np.any(libraries <= 0)
    ):
        raise ValueError("Invalid preparation axes or libraries")
    return cells, genes, rows, libraries


def nuisance_values(
    atlas: FastH5ADLoader,
    cells: np.ndarray,
    rows: np.ndarray,
    libraries: np.ndarray,
    columns: np.ndarray,
) -> np.ndarray:
    """Return mitochondrial percent and mean normalized-log IEG expression.

    The IEG reduction uses the same binary32 scaling and log1p sequence as
    NormalizeLog1p, with full-atlas library sizes from the shared preparation.
    """
    if not np.array_equal(atlas.obs_names[rows], cells):
        raise ValueError("Atlas and prepared cell identities differ")
    mito = np.asarray(atlas.read_obs_column("mitopercent")[rows], dtype=np.float64)
    expression = atlas.read_X_rows_cols(row_idx=rows, col_idx=columns).astype(
        np.float32, copy=False
    )
    if not np.isfinite(expression).all() or np.any(expression < 0):
        raise ValueError("Invalid IEG counts")
    expression *= (10000.0 / libraries).astype(np.float32)[:, None]
    np.log1p(expression, out=expression)
    return np.column_stack((mito, expression.mean(axis=1, dtype=np.float64)))


def resolve_ieg(
    atlas: FastH5ADLoader, symbols: list[str]
) -> tuple[np.ndarray, list[str], list[str]]:
    """Resolve the frozen IEG panel without silently accepting duplicate symbols."""
    if len(set(symbols)) != len(symbols):
        raise ValueError("IEG symbols must be unique")
    atlas_symbols = atlas.read_var_column("gene_name").astype(str)
    indices: list[int] = []
    present: list[str] = []
    missing: list[str] = []
    for symbol in symbols:
        matches = np.flatnonzero(atlas_symbols == symbol)
        if len(matches) > 1:
            raise ValueError(f"Ambiguous IEG symbol: {symbol}")
        if len(matches) == 1:
            indices.append(int(matches[0]))
            present.append(symbol)
        else:
            missing.append(symbol)
    if not indices:
        raise ValueError("Empty IEG inventory")
    return np.asarray(indices, dtype=np.int32), present, missing


def read_raw_nuisance(
    context: StageContext[ExpressionConfig],
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Read the training controls and the pinned immediate-early gene list."""
    cells, genes, rows, libraries = read_training_controls(context)
    with context.input_file("immediate_early_genes").open() as stream:
        authenticate(stream, IEG_SHA256)
        symbols = TypeAdapter(IEG).validate_json(stream.read())["symbols"]
    with open_verified_atlas(context) as atlas:
        columns, present, missing = resolve_ieg(atlas, symbols)
        print(f"Measuring {len(present)} IEG genes for training controls.", flush=True)
        raw = nuisance_values(atlas, cells, rows, libraries, columns)
        ieg_gene_ids = atlas.var_names[columns]
    if not np.isfinite(raw).all():
        raise ValueError("Nonfinite nuisance measurements")
    return cells, genes, raw, np.asarray(present), np.asarray(missing), ieg_gene_ids


def save_nuisance(
    context: StageContext[ExpressionConfig],
    name: str,
    cells: np.ndarray,
    genes: np.ndarray,
    raw: np.ndarray,
    means: np.ndarray,
    stds: np.ndarray,
    present: np.ndarray,
    missing: np.ndarray,
    ieg_gene_ids: np.ndarray,
) -> None:
    """Apply frozen training moments and persist ordered covariate identities."""
    if np.any(stds <= 0) or not np.isfinite(stds).all():
        raise ValueError("Invalid training nuisance variance")
    standardized = ((raw - means) / stds).astype(np.float32)
    if not np.isfinite(standardized).all():
        raise ValueError("Nonfinite standardized nuisance measurements")
    with context.outputs[name].open("wb") as stream:
        np.savez(
            stream,
            cell_ids=cells,
            gene_ids=genes,
            raw=raw,
            standardized=standardized,
            means=means,
            stds=stds,
            names=np.asarray(["mito_percent", "ieg_score"]),
            ieg_symbols=present,
            missing_ieg_symbols=missing,
            ieg_gene_ids=ieg_gene_ids,
        )
    print(f"Saved {name}: {len(cells):,} cells.", flush=True)


@build(config=ExpressionConfig)
def prepare_nuisance(context: StageContext[ExpressionConfig]) -> None:
    """Fit raw covariate mean and population SD on training cells alone."""
    cells, genes, raw, present, missing, ieg_gene_ids = read_raw_nuisance(context)
    save_nuisance(
        context,
        "train_nuisance",
        cells,
        genes,
        raw,
        raw.mean(axis=0),
        raw.std(axis=0, ddof=0),
        present,
        missing,
        ieg_gene_ids,
    )
