"""Replay five CNMF-03 training mass ratios from frozen training data.

This is an independent audit, not a new VIPER metric occurrence. The original
fit's negative-count and mass summaries are checked before any ratio is used.
Both CUDA and NumPy independently accumulate exact mantissa totals by exponent.
"""

import json
import subprocess
import sys
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import numpy as np
import torch
from google.cloud import storage

TRAIN = "957eb247d50a66f776549d6c1a4fd6c64ff8ff8cfa7b57ce8f199320b9dd3ee3"
COEFFICIENTS = "2a0d6dcd7eda44308ad4c135e7388594b8bc4a848c626f18150e1edb124092d9"
BANKS: dict[str, str] = {
    "intercept_clip": "533d2d1d63394ee47669500f267b4c15016214b8b76df4643a810ea9ed525060",
    "preserve_clip": "54adf5e1b5ca15c1c29dcee4cbdb1e1bd6d3a17a6a03b1a07928a8b00a7ac16e",
    "preserve_shift": "88fdbfc28d379a1ac6fd20d2a393f50752169afe31b27a40d1f7153d69860604",
    "remove_clip": "b1b78065b1f844fcbc635faeb49be63e15ed909bb1fc9e53f962ac4bb07881c5",
    "remove_shift": "2a74480c1f7e7ff44bfa854f09f22db5ce39e61740e7a7201e34515b88c7217a",
}


def exact_bins(matrix: torch.Tensor) -> list[int]:
    """Represent a sum of nonnegative binary32 values in units of 2**-149."""
    if (
        matrix.dtype != torch.float32
        or not (torch.isfinite(matrix) & (matrix >= 0)).all().item()
    ):
        raise ValueError("Expected finite nonnegative binary32 coordinates")
    # A bin cannot exceed 2**53; both integer and float64 accumulation are exact.
    if matrix.numel() * ((1 << 24) - 1) >= 1 << 53:
        raise OverflowError("Mantissa bin bound exceeded")
    bits = matrix.contiguous().view(torch.int32).flatten().to(torch.int64)
    exp = (bits >> 23) & 255
    mant = (bits & ((1 << 23) - 1)) + ((exp != 0).to(torch.int64) << 23)
    gpu = torch.zeros(256, dtype=torch.int64, device=matrix.device)
    gpu.scatter_add_(0, exp, mant)

    # Independently decode the host copy of the original binary32 words.
    words = matrix.detach().cpu().numpy().view(np.uint32).ravel()
    e = ((words >> 23) & 255).astype(np.int64)
    m = (words & ((1 << 23) - 1)).astype(np.int64) + ((e != 0).astype(np.int64) << 23)
    cpu = np.bincount(e, weights=m.astype(np.float64), minlength=256).astype(np.int64)
    if not np.array_equal(gpu.cpu().numpy(), cpu):
        raise ArithmeticError("Independent mantissa-bin accumulations differ")
    return [int(x) for x in cpu]


def exact_units(bins: list[int]) -> int:
    """Recover the integer sum, including zero and subnormal values."""
    return sum(m << max(0, e - 1) for e, m in enumerate(bins))


def main() -> None:
    out = Path(sys.argv[1])
    checker = Path(sys.argv[2])
    bucket = storage.Client().bucket("bami-viper-495543090294")
    prefix = "viper/pvd232/bami_fresh_20261214/blobs/"

    def fetch(digest: str) -> bytes:
        raw = bucket.blob(prefix + digest).download_as_bytes(checksum="crc32c")
        if sha256(raw).hexdigest() != digest:
            raise ValueError("Artifact digest mismatch")
        return raw

    torch.set_float32_matmul_precision("highest")
    with np.load(BytesIO(fetch(TRAIN)), allow_pickle=False) as train:
        counts = torch.from_numpy(train["counts"]).to("cuda", dtype=torch.float32)
        libraries = torch.from_numpy(train["library_sizes"]).to(
            "cuda", dtype=torch.float64
        )
        cells, genes = train["cell_ids"], train["gene_ids"]
    with np.load(BytesIO(fetch(COEFFICIENTS)), allow_pickle=False) as c:
        if not np.array_equal(c["cell_ids"], cells) or not np.array_equal(
            c["gene_ids"], genes
        ):
            raise ValueError("Training axis mismatch")
        Q = torch.from_numpy(c["nuisance"]).to("cuda")
        B = torch.from_numpy(c["coefficients"]).to("cuda")
        offsets = torch.from_numpy(c["offsets"]).to("cuda")
        frozen_sd = c["training_sd"]

    # Match transform_expression for arm 101 in frozen source 33f93f3.
    Z = counts.mul_((10_000.0 / libraries).to(torch.float32)[:, None])
    sigma = torch.std(Z.to(torch.float64), dim=0, correction=0)
    if not np.array_equal(sigma.cpu().numpy(), frozen_sd):
        raise ArithmeticError("Frozen population SD differs")
    Z.div_(sigma.to(torch.float32))
    base = exact_bins(Z)
    base_units = exact_units(base)

    results: list[dict[str, object]] = []
    input_bins: list[list[int]] = [base]
    for treatment, digest in BANKS.items():
        # Match treatment_input in the original nuisance fit.
        if treatment == "intercept_clip":
            adjusted = Z - B[0]
            X = adjusted.clamp_min(0)
        else:
            remove = treatment.startswith("remove")
            D = torch.cat((torch.ones_like(Q[:, :1]), Q), dim=1) if remove else Q
            adjusted = Z - D @ (B if remove else B[1:])
            X = (
                adjusted + offsets[0 if remove else 1]
                if treatment.endswith("shift")
                else adjusted.clamp_min(0)
            )

        with np.load(BytesIO(fetch(digest)), allow_pickle=False) as saved:
            if not np.array_equal(saved["cell_ids"], cells) or not np.array_equal(
                saved["gene_ids"], genes
            ):
                raise ValueError("Candidate axis differs")
            if not np.array_equal(saved["training_sd"], frozen_sd):
                raise ValueError("Candidate SD differs")
            count = int((adjusted < 0).sum().item())
            negative = float((-adjusted).clamp_min(0).sum(dtype=torch.float64).item())
            saved_count = int(saved["negative_count"].item())
            saved_negative = float(saved["negative_mass"].item())
            saved_base = float(saved["untreated_total_mass"].item())
            # These originally persisted scalars were numerical summaries.
            if (
                count != saved_count
                or abs(negative - saved_negative) > 1e-6
                or abs(float(Fraction(base_units, 1 << 149)) - saved_base) > 1e-6
            ):
                raise ArithmeticError(
                    f"Original diagnostic does not replay: {treatment}, {count}, {saved_count}, {negative}, {saved_negative}"
                )

        bins = exact_bins(X)
        input_bins.append(bins)
        ratio = Fraction(exact_units(bins), base_units)
        results.append(
            {
                "treatment": treatment,
                "candidate_sha256": digest,
                "negative_count": count,
                "negative_mass": negative,
                "untreated_mass_original": saved_base,
                "ratio_exact": str(ratio),
                "ratio": float(ratio),
            }
        )
        print(
            f"{treatment}: {100 * float(ratio):.6f}% mass; negative count {count}",
            flush=True,
        )

    packet = json.dumps(input_bins, separators=(",", ":")).encode()
    result = subprocess.run(
        [str(checker)], input=packet, stdout=subprocess.PIPE, check=True
    )
    ratios = json.loads(result.stdout)
    if [Fraction(x) for x in ratios] != [
        Fraction(str(row["ratio_exact"])) for row in results
    ]:
        raise ArithmeticError("Lean replay differs from exact Python arithmetic")
    report = {
        "training_sha256": TRAIN,
        "coefficients_sha256": COEFFICIENTS,
        "source_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "checker_sha256": sha256(checker.read_bytes()).hexdigest(),
        "input_sha256": sha256(packet).hexdigest(),
        "output_sha256": sha256(result.stdout).hexdigest(),
        "scope": "Frozen-input GPU transformation; independently agreeing exact CUDA/NumPy mantissa bins; Lean exact bin reduction and ratio. Not a VIPER MetricResult.",
        "bins": input_bins,
        "results": results,
    }
    out.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
