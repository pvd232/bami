"""Decode candidate annotation NPZ bytes without BAMI or NumPy.

Only the five documented NPY arrays, little-endian Unicode axes, and
row-major Boolean data are accepted. This process checks serialization;
Lean independently assigns the biological meaning of every coordinate.
"""

import ast
import json
import re
import struct
import sys
import zipfile
from pathlib import Path

AXES = ("hgnc_ids", "annotation_ids", "annotation_labels", "annotation_families")


def read_npy(data: bytes) -> tuple[str, tuple[int, ...], bytes]:
    """Return dtype, shape, and exact array payload under the accepted NPY grammar."""
    if data[:6] != b"\x93NUMPY" or len(data) < 10:
        raise ValueError("Invalid NPY magic")
    version = tuple(data[6:8])
    if version == (1, 0):
        header_size, start, encoding = (
            struct.unpack_from("<H", data, 8)[0],
            10,
            "latin1",
        )
    elif version in ((2, 0), (3, 0)):
        header_size, start = struct.unpack_from("<I", data, 8)[0], 12
        encoding = "utf8" if version == (3, 0) else "latin1"
    else:
        raise ValueError("Unsupported NPY version")
    end = start + header_size
    if end > len(data) or end % 16 or data[end - 1 : end] != b"\n":
        raise ValueError("Invalid NPY header length")
    header = ast.parse(data[start:end].decode(encoding).strip(), mode="eval").body
    if not isinstance(header, ast.Dict) or len(header.keys) != 3:
        raise ValueError("Invalid NPY header")
    values = ast.literal_eval(header)
    if set(values) != {"descr", "shape", "fortran_order"}:
        raise ValueError("Duplicate or unexpected NPY header fields")
    descr, shape = values["descr"], values["shape"]
    if values["fortran_order"] is not False or not isinstance(descr, str):
        raise ValueError("Unexpected NPY layout or dtype")
    if not isinstance(shape, tuple) or any(type(n) is not int or n < 0 for n in shape):
        raise ValueError("Invalid NPY shape")
    return descr, shape, data[end:]


def read_axis(data: bytes) -> list[str]:
    """Decode fixed-width Unicode values, rejecting embedded NULs and invalid codepoints."""
    dtype, shape, raw = read_npy(data)
    match = re.fullmatch(r"<U([1-9][0-9]*)", dtype)
    if match is None or len(shape) != 1:
        raise ValueError("Expected a little-endian Unicode axis")
    width = 4 * int(match[1])
    if len(raw) != shape[0] * width:
        raise ValueError("Axis payload length mismatch")
    values = []
    for offset in range(0, len(raw), width):
        value = raw[offset : offset + width].decode("utf-32-le").rstrip("\0")
        if "\0" in value:
            raise ValueError("Embedded NUL in axis")
        values.append(value)
    return values


def decode(candidate: Path, axes_path: Path, payload_path: Path) -> None:
    """Validate the five members and emit only the axes and original Boolean bytes."""
    with zipfile.ZipFile(candidate) as archive:
        expected = {"matrix.npy", *(f"{name}.npy" for name in AXES)}
        if (
            len(archive.namelist()) != len(expected)
            or set(archive.namelist()) != expected
        ):
            raise ValueError("Unexpected, missing, or duplicate NPZ member")
        axes = {name: read_axis(archive.read(f"{name}.npy")) for name in AXES}
        dtype, shape, raw = read_npy(archive.read("matrix.npy"))
    rows, columns = len(axes["hgnc_ids"]), len(axes["annotation_ids"])
    if any(len(axes[name]) != columns for name in AXES[1:]):
        raise ValueError("Column axis length mismatch")
    if dtype != "|b1" or shape != (rows, columns) or len(raw) != rows * columns:
        raise ValueError("Matrix dtype, shape, or payload length mismatch")
    axes_path.write_text(json.dumps(axes, ensure_ascii=False), encoding="utf-8")
    payload_path.write_bytes(raw)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("Expected candidate NPZ, axes JSON, and raw payload paths")
    decode(*(Path(arg) for arg in sys.argv[1:]))
