"""Measure retained centers and plot the independently verified observations.

Use the recovered December 14 fit and approved checker from the README.

    uv run --locked python scripts/verify_center_cosine.py "$BAMI_SAVED_RUN" \
        "$HOME/verified-diagnostics" --checker "$VIPER_CHECKER" \
        --sha256 "$APPROVED_CHECKER_SHA256" --all-pairs
"""

from argparse import ArgumentParser
from pathlib import Path

from viper import diagnostics
from viper.references import FileIdentity
from viper.visualization import diagnostic_svg

from bami.diagnostics.saved_fit import ROOT, diagnostic_plan


@diagnostics.session()
def main() -> None:
    """Keep the reference separately from the original two-worker record."""
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("store", type=Path)
    parser.add_argument("--checker", required=True, type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument(
        "--policy", choices=("bitwise", "absolute", "attribution"), default="bitwise"
    )
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument(
        "--all-pairs",
        action="store_true",
        help="Compare every unordered pair of retained centers in source order.",
    )
    args = parser.parse_args()

    # 1. Pin the checker and derive the ordered pairs from the saved fit.
    pin = FileIdentity(sha256=args.sha256, bytes=args.checker.stat().st_size)
    plan, artifact = diagnostic_plan(
        args.run, pin, args.policy, args.repetitions, all_pairs=args.all_pairs
    )
    # 2. Reserve a fresh run for measurement and independent verification.
    origin = diagnostics.new_origin("inspect_control_programs")
    # Run cosine_similarity on control_programs.npz and capture its reference.
    ref = diagnostics.execute(
        plan,
        root=ROOT,
        artifact=artifact,
        binary=args.checker,
        origin=origin,
        store=args.store,
    )
    # 3. Save the plan and reference so each field retains its execution identity.
    parent = args.store / origin.run
    (parent / "plan.json").write_text(plan.model_dump_json(indent=2))
    pointer = parent / "reference.json"
    pointer.write_text(ref.model_dump_json(indent=2))
    # 4. Reload reference.json and verify its link to the stored observations.
    saved = diagnostics.DiagnosticRef.model_validate_json(pointer.read_bytes())
    record = diagnostics.reload(
        plan, saved, root=ROOT, artifact=artifact, binary=args.checker, store=args.store
    )
    # 5. Plot the reloaded fields without running cosine_similarity again.
    report = parent / "diagnostic.svg"
    report.write_text(diagnostic_svg(record), encoding="utf-8")
    print(pointer)
    print(report)
    print(plan.policy, len(record.fields), "measurements")
    if not args.all_pairs:
        print(record.select("center_cosine").field.model_dump_json())


if __name__ == "__main__":
    main()
