"""Assign each K562 intervention to one experimental split in catalog order.

TxPert defines validation and test membership. Training includes every other
catalog intervention, including 970 absent from the released benchmark.
The catalog supplies the identities. Byte i describes catalog row i.
"""

import pickletools
import zlib
from collections import Counter
from enum import IntEnum
from hashlib import sha256

from viper.authoring import StageDraft, download
from viper.config import BuildConfig
from viper.http import HttpRequestSpec, HttpRetrievalPolicy
from viper.outputs import output
from viper.roles import DataRole
from viper.stages import StageContext, build

from bami.data.gene_catalog import GeneIdentity, load_gene_catalog


class Split(IntEnum):
    """Unsigned byte values persisted by BAMI. These differ from cell population IDs."""

    FIT = 0
    TUNE = 1
    HOLD = 2


# These pins bind the positional vector to one specific interpretation.
CATALOG_SHA256 = "dc800911c795022e04a223df067929bf12f33b4d8ab60bed61c36c7efb5ee499"
PARTITION_SHA256 = "3714a882c638731b9cdbed0ba88fcf98bb27e6a34ae699174e84fa2ef208053f"
TXPERT_SHA256 = "d05a0fe13bf24a4892a54ed8840d67c0a8322456e8a7ba50625b3ab0dd6f464c"


def txpert_download() -> StageDraft:
    """Retrieve only K562_single_cell_line/splits/train_test_split.pkl.

    The central directory of this Zenodo release locates the ZIP local header
    at 678051103. Skip its 111 header, name and extra bytes to fetch the raw
    DEFLATE stream. Require a partial response and authenticate its contents.
    """
    return download(
        stage_id="download_txpert_split",
        inputs={
            "txpert_deflate": HttpRequestSpec(
                url="https://zenodo.org/api/records/15420279/files/K562_single_cell_line.zip/content",
                version="zenodo:15420279:K562_single_cell_line/splits/train_test_split.pkl",
                headers={
                    "range": "bytes=678051214-678055770",
                    "accept-encoding": "identity",
                },
                expected_body_bytes=4557,
                expected_body_sha256="eb6cb0b8bde64d7abd39321967e45a460bf206782b5c5a5656afc90315f23e65",
            )
        },
        outputs={
            "txpert_deflate": output(
                relative_path="train_test_split.deflate", data_role=DataRole.TRAIN
            )
        },
        http="httpx",
        policy=HttpRetrievalPolicy(
            allowed_schemes=frozenset({"https"}),
            allowed_hosts=frozenset({"zenodo.org"}),
            allowed_ports=frozenset({443}),
            accepted_statuses=frozenset({206}),
            max_redirects=0,
            max_body_bytes=4557,
            timeout_seconds=90,
        ),
    )


def partition_catalog(raw: bytes) -> list[GeneIdentity]:
    """Authenticate the ordered atlas-symbol to HGNC mapping before indexing it."""
    if sha256(raw).hexdigest() != CATALOG_SHA256:
        raise ValueError("Unexpected gene catalog for the K562 partition")
    return load_gene_catalog(raw)


def txpert_assignments(source: bytes) -> dict[str, Split]:
    """Read the pinned TxPert K562 train_test_split.pkl without executing pickle.

    The release stores three lists of single interventions named SYMBOL+ctrl
    and one untreated train entry named ctrl. Inspect its literal strings only
    after verifying the entire member. Reject repeats, including split overlap.
    """
    if sha256(source).hexdigest() != TXPERT_SHA256:
        raise ValueError("Unexpected TxPert split file")
    names = {"train": Split.FIT, "val": Split.TUNE, "test": Split.HOLD}
    assigned: dict[str, Split] = {}
    split = None
    for opcode, text, _ in pickletools.genops(source):
        if opcode.name != "SHORT_BINUNICODE":
            continue
        if text in names:
            split = names[text]
        elif text == "ctrl" and split == Split.FIT:
            continue
        else:
            symbol, separator, control = text.partition("+")
            if split is None or not symbol or not separator or control != "ctrl":
                raise ValueError(f"Unexpected TxPert intervention {text!r}")
            if symbol in assigned:
                raise ValueError(f"Repeated TxPert intervention {symbol}")
            assigned[symbol] = split
    counts = Counter(assigned.values())
    if tuple(counts[k] for k in Split) != (733, 82, 272):
        raise ValueError("Unexpected TxPert gene counts")
    return assigned


def partition_bytes(catalog: list[GeneIdentity], assigned: dict[str, Split]) -> bytes:
    """Project validated assignments onto the unique catalog axis.

    TxPert members must resolve exactly once. Walking the catalog gives all
    three splits the same ordering rule, regardless of source list order.
    """
    symbols = [row["perturbation_symbol"] for row in catalog]
    if missing := assigned.keys() - set(symbols):
        raise ValueError(f"TxPert symbols absent from the catalog: {sorted(missing)}")
    return bytes(assigned.get(symbol, Split.FIT) for symbol in symbols)


def check_partition(vector: bytes) -> None:
    """Check the frozen K562 vector, including changes that preserve counts."""
    if len(vector) != 2057 or tuple(vector.count(k) for k in Split) != (1703, 82, 272):
        raise ValueError("Invalid K562 partition length, codes or split sizes")
    if sha256(vector).hexdigest() != PARTITION_SHA256:
        raise ValueError("Unexpected catalog assignments")


@build(config=BuildConfig)
def build_gene_partitions(context: StageContext[BuildConfig]) -> None:
    """Publish the original TxPert member and the catalog-aligned uint8 vector.

    VIPER supplies the authenticated DEFLATE stream of the ZIP member and the
    gene_catalog used by the annotation matrix. The saved source and the assignment
    vector make it possible to audit each catalog row independently.
    """
    catalog = partition_catalog(context.input_file("gene_catalog").read_bytes())
    compressed = context.input_file("txpert_deflate").read_bytes()
    source = zlib.decompress(compressed, wbits=-zlib.MAX_WBITS)
    vector = partition_bytes(catalog, txpert_assignments(source))
    check_partition(vector)
    context.outputs["txpert_split"].write_bytes(source)
    context.outputs["gene_partitions"].write_bytes(vector)
