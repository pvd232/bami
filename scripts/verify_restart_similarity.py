"""Replay true cosine and verify the two annotated VIPER runs in the paper.

Restore inputs/ as described by scripts/restart_report.py. From the BAMI root run
    uv run --locked python -B -m scripts.verify_restart_similarity --run 01MA5BMMX54TYC7QWYDHX6JW5S --coverage-run 01MA5BPWJE4D9H7H5GM9SKDDR4
Append --check to replay the existing paper. For a new analysis use the IDs from
scripts/control_similarity.py and scripts.control_coverage.run_analysis.
"""

import argparse
import json
import struct
import subprocess
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from viper import api, artifact, metrics
from viper._lean_replay import verify
from viper.ontology import ArtifactRef

from bami.diagnostics import portable_reference as reference
from bami.diagnostics.population_rate import population_rate
from bami.diagnostics.restart_coverage import (
    complete_programs,
    complete_share,
    mean_coverage,
    retained_programs,
)
from bami.diagnostics.restart_panel import recover_panel
if __package__:
    from .control_coverage import paper_for_run
    from .recovery_paper import bind_recovery
else:
    from control_coverage import paper_for_run
    from recovery_paper import bind_recovery


def analyze(inputs: Path) -> dict:
    """Evaluate the authenticated restart panel with BAMI's Lean evaluator."""

    # 1. Authenticate the original fit, gene axis and comparison inventory.
    fit = recover_panel(inputs)

    # 2. Preserve every binary32 coordinate as its original unsigned word.
    # Lean performs the numerical decoding and arithmetic.
    rows = [struct.unpack("<2000I", row) for row in fit.bits]

    # 3. Supply the original assignments, candidate vectors and program pairs.
    # Lean independently reconstructs the eligible restart comparisons.
    packet = [fit.labels, [rows, fit.pairs]]

    reply = subprocess.run(
        ["lean/.lake/build/bin/restartSimilarity"],
        input=json.dumps(packet, separators=(",", ":")).encode(),
        stdout=subprocess.PIPE,
        check=True,
    )

    report = json.loads(reply.stdout)

    # 4. Require the same comparison identities in the same order.
    observed = [tuple(row["key"]) for row in report["comparisons"]]

    expected = [key for key, _ in fit.entries]

    if observed != expected:
        raise ValueError("Lean comparison keys differ from the archive")

    return report


BASELINE = "46a659d3e09619824778f191056d1a5687266088ec81c833dd0ec2b2593e46ef"
INPUTS = Path("inputs")
NUMBERS = Path("paper/latex/similarity.tex")


def validate_panel(report: dict, expected: dict) -> None:
    """Compare every identity, endpoint, sign and binary64 word by type and value."""
    if json.dumps(report, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("saved diagnostic differs from the independent Lean replay")


def check_baseline(report: dict) -> int:
    """Count changed winners against the exact original dot-product reference."""
    records = reference.reference(reference.source(INPUTS))
    if sha256(b"".join(row.wire() for row in records)).hexdigest() != BASELINE:
        raise ValueError("dot-product baseline differs from the original panel")
    changed = 0
    for old, new in zip(records, report["comparisons"], strict=True):
        if old.key != tuple(new["key"]):
            raise ValueError("comparison identity changed")
        changed += old.sign != new["sign"]
    return changed


def number(bounds: dict) -> str:
    """Display a decimal only when the complete enclosure rounds to it."""
    lower, upper = (format(Fraction(bounds[key]), ".4f") for key in ("lower", "upper"))
    if lower != upper:
        raise ArithmeticError("ambiguous printed decimal")
    return lower


def render(report: dict, changed: int) -> bytes:
    """Generate the independently replayed numbers consumed by the TeX section."""
    values = {
        "ProgramConsistency": number(report["mean_consistency"]),
        "MeanSeparation": number(report["mean_separation"]),
        "ComparisonCount": len(report["comparisons"]),
        "OriginalWins": report["original_favored"],
        "SwapWins": report["swap_favored"],
        "ComparisonTies": report["ties"],
        "ChangedWinners": changed,
    }
    return "".join(
        rf"\newcommand{{\{key}}}{{{value}}}" + "\n" for key, value in values.items()
    ).encode()


def main() -> None:
    """Compare the full panel, certify the share and replay the combined paper."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    parser.add_argument("--coverage-run", required=True)
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--recovery-run",
        help="Add the split-half experiment from scripts/control_recovery.py",
    )
    parser.add_argument(
        "--cpu-replay",
        type=Path,
        help="Compare precomputed CPU JSONL instead of rerunning the splits",
    )
    args = parser.parse_args()
    if args.cpu_replay and not args.recovery_run:
        parser.error("--cpu-replay requires --recovery-run")

    # 5. Resolve the saved diagnostic output and its two producing computations.
    payload = artifact(args.run, "similarity", stage="measure_similarity").read_bytes()
    report = json.loads(payload)
    summary_id, rate_id = report.pop("summary"), report.pop("rate")
    results = [
        n.citation.digest
        for n in api.lineage(run=args.run).nodes
        if n.kind == "metric_result" and n.citation is not None
    ]
    if sorted(results) != sorted([summary_id, rate_id]) or summary_id == rate_id:
        raise ValueError("unexpected results in similarity lineage")
    summary = metrics.load(ArtifactRef(digest=summary_id))
    rate = metrics.load(ArtifactRef(digest=rate_id))

    # 6. Replay the Lean source and rebuild its executable outside the stage.
    verify(
        Path("lean").resolve(),
        [
            "Bami.Certification.Selection",
            "Bami.Certification.Reference",
            "Bami.Metrics.Cosine",
            "Bami.Metrics.RestartSimilarity",
        ],
        targets=("restartSimilarity",),
    )
    validate_panel(report, analyze(INPUTS))
    changed = check_baseline(report)

    # 7. Check the actual recorded words, including the three native counts.
    fields = {
        name: report[name]["bits"] for name in ("mean_consistency", "mean_separation")
    }
    for name in ("original_favored", "swap_favored", "ties"):
        fields[name] = struct.unpack(">Q", struct.pack(">d", report[name]))[0]
    if (
        summary.metric_id != "restart_summary"
        or summary.status != "native"
        or dict(summary.fields) != fields
        or len(summary.fields) != len(fields)
    ):
        raise ValueError("restart summary differs from replay")
    share = Fraction(report["original_favored"], len(report["comparisons"]))
    if (
        rate.metric_id != "population_rate"
        or rate.status != "certified"
        or rate.exact("value") != share
    ):
        raise ValueError("certified share differs from replay")
    print(
        "Matched Lean for",
        len(report["programs"]),
        "programs and",
        len(report["comparisons"]),
        "comparisons. Changed winners",
        changed,
        flush=True,
    )

    # 8. Bind only certified values through VIPER. Replay the remaining numbers
    # separately and include the generated TeX in the paper's source digest.
    metrics.compile_many(
        retained_programs,
        complete_programs,
        complete_share,
        mean_coverage,
        population_rate,
    )
    paper = paper_for_run(args.coverage_run)
    paper.bind("OriginalShare", computation=population_rate, result=rate, format=".2%")
    if args.recovery_run:
        bind_recovery(paper, args.recovery_run, args.check, args.cpu_replay)
    numbers = render(report, changed)
    if args.check:
        if NUMBERS.read_bytes() != numbers:
            raise ValueError("paper values differ from Lean replay")
    else:
        NUMBERS.write_bytes(numbers)
        paper.build()
    print("Verified", paper.verify())


if __name__ == "__main__":
    main()
