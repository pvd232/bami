"""Digest the actual H5AD matrix, independent of its on-disk layout."""

import hashlib
import io
import json
import sys
import time
from pathlib import Path


def layouts(values):
    import h5py
    import numpy as np

    # Isolate the encoding and selection costs from disk/network on a sample.
    take = np.arange(3, len(values), 25)
    for rows, codec in [(0, None), (1, None), (1, "gzip"), (8, "gzip"), (8, "lzf")]:
        options = {}
        if rows:
            options["chunks"] = (rows, values.shape[1])
        else:
            options["chunks"] = True
        if codec:
            options["compression"] = codec
            if codec == "gzip":
                options["compression_opts"] = 1
        stream = io.BytesIO()
        t0 = time.monotonic()
        with h5py.File(stream, "w") as f:
            f.create_dataset("X", data=values, **options)
        elapsed = time.monotonic() - t0
        with h5py.File(stream, "r") as f:
            ds = f["X"]
            t0 = time.monotonic()
            selected = ds[take, :]
            read = time.monotonic() - t0
            assert selected.tobytes() == values[take, :].tobytes()
            assert ds[:].tobytes() == values.tobytes()
            print(
                json.dumps(
                    {
                        "chunks": ds.chunks,
                        "codec": codec,
                        "fraction": round(stream.getbuffer().nbytes / values.nbytes, 4),
                        "encode_s": round(elapsed, 4),
                        "selection_s": round(read, 4),
                        "sample_shape": values.shape,
                    }
                )
            )


def check(stream, trial=False):
    import h5py

    with h5py.File(stream, "r") as f:
        matrix = f["X"]
        if trial:
            layouts(matrix[:8192])
        sha = hashlib.sha256()
        for start in range(0, matrix.shape[0], 2048):
            sha.update(matrix[start : start + 2048, :])
        print(
            json.dumps(
                {
                    "shape": matrix.shape,
                    "dtype": str(matrix.dtype),
                    "chunks": matrix.chunks,
                    "compression": matrix.compression,
                    "sha256": sha.hexdigest(),
                }
            )
        )


if __name__ == "__main__":
    # Capture an open read handle before offload, start I/O after measurement.
    folder = Path(sys.argv[1])
    stop = time.monotonic() + 5400
    handle = None
    while time.monotonic() < stop:
        if handle is None:
            for root in (
                Path(".viper/workspaces"),
                Path("experiments"),
                Path(".viper/store"),
            ):
                for file in root.rglob("slim_atlas.h5ad"):
                    if file.is_file() and file.stat().st_size > 100_000_000:
                        handle = file.open("rb")
                        print("Captured", file)
                        break
                if handle is not None:
                    break
        status = json.loads((folder / "meta.json").read_text())
        if "exit_code" in status:
            assert status["exit_code"] == 0
            assert handle is not None
            with handle:
                check(handle, "--trial" in sys.argv)
            break
        time.sleep(4)
