"""Exercise the isolated NPZ decoder and compiled Lean checker with corruptions."""

import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pytest
from viper._lean_replay import verify

from bami.data.annotation_checker import verify_candidate
from bami.data.annotation_matrix import UNIPROT_COLUMNS

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def verifier() -> tuple[bytes, bytes]:
    """Compile and replay the actual checker used by production."""
    verify(
        ROOT / "lean",
        [
            "Bami.Annotations",
            "Bami.GeneCatalog",
            "Bami.AnnotationCheck",
            "Bami.AnnotationSources",
            "VerifyAnnotations",
        ],
        targets=("verifyAnnotations",),
    )
    return (
        (ROOT / "scripts/data/decode_annotation_npz.py").read_bytes(),
        (ROOT / "lean/.lake/build/bin/verifyAnnotations").read_bytes(),
    )


def sources() -> tuple[bytes, bytes, list[bytes]]:
    """Two protein-producing genes and one ineligible locus share an ontology."""
    catalog = [
        {"perturbation_symbol": symbol, "hgnc_id": f"HGNC:{i}"}
        for i, symbol in enumerate(("A", "B", "C"), 1)
    ]
    genes: list[dict[str, str | list[str] | list[int]]] = [
        {
            "hgnc_id": f"HGNC:{i}",
            "status": "Approved",
            "locus_type": "gene with protein product" if i < 3 else "pseudogene",
            "uniprot_ids": [f"P{i}"],
        }
        for i in range(1, 4)
    ]
    genes[0].update({"gene_group_id": [7], "gene_group": ["Group"]})
    rows = [
        UNIPROT_COLUMNS,
        ("P1", "binding [GO:0000001]", "", "", "Common", "", ""),
        ("P2", "", "", "nucleus [GO:0000002]", "Common", "", ""),
    ]
    return (
        json.dumps(catalog).encode(),
        json.dumps({"response": {"docs": genes}}).encode(),
        ["\n".join("\t".join(row) for row in rows).encode()],
    )


def candidate() -> dict[str, np.ndarray]:
    """Expected source-derived matrix and canonical axes for the synthetic sources."""
    return {
        "matrix": np.array([[1, 1, 0, 1], [0, 0, 1, 1], [0, 0, 0, 0]], dtype=bool),
        "hgnc_ids": np.array(["HGNC:1", "HGNC:2", "HGNC:3"]),
        "annotation_ids": np.array(
            ["HGNC_GROUP:7", "GO:0000001", "GO:0000002", "KW:Common"]
        ),
        "annotation_labels": np.array(["Group", "binding", "nucleus", "Common"]),
        "annotation_families": np.array(["hgnc_group", "go_mf", "go_cc", "keyword"]),
    }


def encode(arrays: dict[str, np.ndarray]) -> bytes:
    """Serialize a candidate through NumPy, independently of the reader."""
    buffer = io.BytesIO()
    np.savez_compressed(buffer, allow_pickle=False, **arrays)  # type: ignore[bad-argument-type]
    return buffer.getvalue()


def check(
    payload: bytes,
    verifier: tuple[bytes, bytes],
    *,
    source_data: tuple[bytes, bytes, list[bytes]] | None = None,
) -> None:
    """Invoke the same publication gate as the matrix stage."""
    catalog, hgnc, chunks = sources() if source_data is None else source_data
    decoder, checker = verifier
    verify_candidate(
        payload,
        catalog=catalog,
        hgnc=hgnc,
        uniprot=chunks,
        decoder=decoder,
        checker=checker,
    )


def test_correct_candidate(verifier: tuple[bytes, bytes]) -> None:
    """Accept exactly the source-derived matrix, including its empty row."""
    check(encode(candidate()), verifier)


@pytest.mark.parametrize(
    "mutation",
    [
        "false_negative",
        "false_positive",
        "balanced_swap",
        "rows",
        "columns",
        "duplicate",
        "label",
        "family",
        "extra_column",
        "missing_column",
        "uint8",
        "fortran",
        "shape",
        "extra_member",
        "old_catalog",
        "missing_accession",
        "extra_accession",
        "duplicate_accession",
        "group_mismatch",
        "nonboolean_byte",
        "truncated",
        "duplicate_member",
    ],
)
def test_reject_corruption(verifier: tuple[bytes, bytes], mutation: str) -> None:
    """Reject membership, axis, source, and serialization corruption independently."""
    arrays = candidate()
    catalog, hgnc, chunks = sources()
    if mutation == "false_negative":
        arrays["matrix"][0, 1] = False
    elif mutation == "false_positive":
        arrays["matrix"][2, 1] = True
    elif mutation == "balanced_swap":
        arrays["matrix"][0, 1] = False
        arrays["matrix"][0, 2] = True
    elif mutation == "rows":
        arrays["hgnc_ids"] = arrays["hgnc_ids"][[1, 0, 2]]
        arrays["matrix"] = arrays["matrix"][[1, 0, 2]]
    elif mutation == "columns":
        indices = [1, 0, 2, 3]
        for key in ("annotation_ids", "annotation_labels", "annotation_families"):
            arrays[key] = arrays[key][indices]
        arrays["matrix"] = arrays["matrix"][:, indices]
    elif mutation == "duplicate":
        arrays["annotation_ids"][1] = arrays["annotation_ids"][0]
    elif mutation == "label":
        arrays["annotation_labels"][1] = "other"
    elif mutation == "family":
        arrays["annotation_families"][1] = "go_bp"
    elif mutation in ("extra_column", "missing_column"):
        for key in ("annotation_ids", "annotation_labels", "annotation_families"):
            arrays[key] = (
                np.append(arrays[key], "extra")
                if mutation == "extra_column"
                else arrays[key][:-1]
            )
        arrays["matrix"] = (
            np.column_stack((arrays["matrix"], np.zeros(3, dtype=bool)))
            if mutation == "extra_column"
            else arrays["matrix"][:, :-1]
        )
    elif mutation == "uint8":
        arrays["matrix"] = arrays["matrix"].astype(np.uint8)
    elif mutation == "fortran":
        arrays["matrix"] = np.asfortranarray(arrays["matrix"])
    elif mutation == "shape":
        arrays["matrix"] = arrays["matrix"][:2]
    elif mutation == "extra_member":
        arrays["extra"] = np.zeros(1)
    elif mutation == "old_catalog":
        catalog = catalog.replace(b"perturbation_symbol", b"source_label")
    elif mutation == "missing_accession":
        chunks = [b"\n".join(chunks[0].splitlines()[:-1])]
    elif mutation == "extra_accession":
        chunks = [chunks[0] + b"\nP3\t\t\t\t\t\t"]
    elif mutation == "duplicate_accession":
        chunks = [chunks[0], chunks[0]]
    elif mutation == "group_mismatch":
        hgnc = hgnc.replace(b'"gene_group": ["Group"]', b'"gene_group": []')
    payload = encode(arrays)
    if mutation == "truncated":
        payload = payload[:-10]
    elif mutation in ("nonboolean_byte", "duplicate_member"):
        output = io.BytesIO()
        with (
            zipfile.ZipFile(io.BytesIO(payload)) as original,
            zipfile.ZipFile(output, "w") as changed,
        ):
            for name in original.namelist():
                data = original.read(name)
                if mutation == "nonboolean_byte" and name == "matrix.npy":
                    data = data[:-1] + b"\x02"
                changed.writestr(name, data)
            if mutation == "duplicate_member":
                with pytest.warns(UserWarning, match="Duplicate name"):
                    changed.writestr("matrix.npy", original.read("matrix.npy"))
        payload = output.getvalue()
    with pytest.raises(ValueError, match="Annotation verification rejected"):
        check(payload, verifier, source_data=(catalog, hgnc, chunks))
