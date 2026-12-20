"""Run the three new paired 101 intercept thresholds and their shared scores."""

import json
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from typing import cast

from viper import artifact

from bami.data.cnmf_nuisance import THRESHOLD_ARMS, Treatment
from bami.diagnostics.cnmf_bank_sources import INPUTS
from scripts.cnmf_background import fit_background
from scripts.cnmf_nuisance_scores import (
    bank_name,
    hydrate_inputs,
    load_receipt,
    score_arm,
)


def restore_candidate(treatment: Treatment, fit_receipt: Path) -> tuple[str, str]:
    """Authenticate the producer-bound candidate bytes for the shared scorer."""
    record = json.loads(fit_receipt.read_text())
    run_id = str(record["run_id"])
    manifest = str(record["manifest"])
    raw = artifact(manifest, "candidates", stage=f"fit_{treatment}").read_bytes()
    digest = sha256(raw).hexdigest()
    path = INPUTS / f"{bank_name(treatment)}.npz"
    if path.exists() and sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Existing candidate payload differs from the frozen fit")
    path.write_bytes(raw)
    print(f"CNMF03B_THRESHOLD_CANDIDATE {treatment} {digest}", flush=True)
    return run_id, digest


def main() -> None:
    """Persist each fit receipt before proceeding; score banks without refitting."""
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--receipts", type=Path, required=True)
    parser.add_argument("--kind", choices=("fit", "score", "all"), default="all")
    parser.add_argument("--arms", nargs="+", choices=THRESHOLD_ARMS)
    args = parser.parse_args()

    arms = (
        tuple(cast(Treatment, name) for name in args.arms)
        if args.arms
        else THRESHOLD_ARMS
    )
    receipt = load_receipt()
    hydrate_inputs(receipt)
    args.receipts.mkdir(parents=True, exist_ok=True)

    # Fit every missing bank before carrying out the slower grading work; the
    # immutable candidate receipt survives an interruption between the phases.
    if args.kind in ("fit", "all"):
        for treatment in arms:
            path = args.receipts / f"{treatment}_fit.json"
            if path.exists():
                continue
            run_id, manifest = fit_background(treatment, receipt["untreated_sha256"])
            path.write_text(json.dumps({"run_id": run_id, "manifest": manifest}) + "\n")

    if args.kind in ("score", "all"):
        for treatment in arms:
            score_receipt = args.receipts / f"{treatment}_score.txt"
            if score_receipt.exists():
                continue
            fit_receipt = args.receipts / f"{treatment}_fit.json"
            run_id, digest = restore_candidate(treatment, fit_receipt)
            result = score_arm(treatment, run_id, digest)
            score_receipt.write_text(result + "\n")


if __name__ == "__main__":
    main()
