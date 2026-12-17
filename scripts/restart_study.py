"""Rebuild the provisional study from checked measurements on the current host.

From the BAMI root with the private handoff inputs, a pinned build of VIPER's
verifyPortableOutput, and the viper-probe for this host, run

    python scripts/restart_study.py "$BAMI_PORTABLE_INPUTS" "$BAMI_PORTABLE_RECORDS" "$DEST" \
        --checker "$CHECKER" --sha256 "$VIPER_CHECKER_SHA256" --probe "$PROBE" \
        --receipt "$BAMI_PORTABLE_RECEIPT"

PB-04 records the original Mac receipt. To create new evidence on a second
host, use --fresh instead of --receipt and choose an unused records directory.
Read the checker hash from the host's verified build record. DEST is always new.
"""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path

from bami.diagnostics import portable_comparison as comparison
from bami.diagnostics import portable_report as report
from bami.diagnostics.checker import PINS


def fingerprint(file: Path) -> str:
    """Compare the actual bytes to an independently supplied checker identity."""
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main() -> None:
    """Separate an explicit new measurement from the default offline workflow."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("records", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--checker", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--probe", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fresh", action="store_true")
    mode.add_argument("--receipt")
    args = parser.parse_args()
    # 1. Reject changed executables and occupied destinations before expensive work.
    if args.destination.exists():
        parser.error("choose a new table directory")
    host = platform.system(), platform.machine()
    if (
        fingerprint(args.checker) != args.sha256
        or fingerprint(args.probe) != PINS[host].sha256
    ):
        parser.error("different checker or center probe")
    receipt = args.receipt
    if args.fresh:
        # 2. Build the independent rational oracle with site packages disabled.
        args.records.mkdir(mode=0o700, parents=True, exist_ok=False)
        script = (
            Path(__file__).resolve().parents[1]
            / "src/bami/diagnostics/portable_reference.py"
        )
        with (args.records / "reference.jsonl").open("xb") as stream:
            subprocess.run(
                [sys.executable, "-I", "-B", "-S", str(script), str(args.inputs)],
                stdout=stream,
                check=True,
            )
        # 3. Each worker reconstructs its own ordered means and dot products.
        receipt = comparison.launch(args.inputs, args.records, args.checker, args.probe)
        print(json.dumps({"fresh_receipt": receipt}), flush=True)
    # 4. Reopen both records. VIPER checks the exact grouped results in Lean.
    report.build(
        args.inputs, args.records, receipt, args.checker, args.probe, args.destination
    )
    manifest = args.destination / "manifest.json"
    info = json.loads(manifest.read_bytes())
    # 5. The table commitment excludes host-specific tool and execution identities.
    print(
        json.dumps(
            {
                "status": info["status"],
                "host": host,
                "receipt": receipt,
                "manifest": fingerprint(manifest),
                "tables": comparison.source.digest(
                    comparison.source.canonical(info["tables"])
                ),
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
