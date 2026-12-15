"""Run the offline center diagnostic and reload its original observation."""

from argparse import ArgumentParser
from pathlib import Path

from viper import diagnostics
from viper.references import FileIdentity

from bami.diagnostics.saved_fit import ROOT, diagnostic_plan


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
    args = parser.parse_args()
    pin = FileIdentity(sha256=args.sha256, bytes=args.checker.stat().st_size)
    plan, artifact = diagnostic_plan(args.run, pin, args.policy, args.repetitions)
    origin = diagnostics.new_origin("inspect_control_programs")
    ref = diagnostics.execute(
        plan,
        root=ROOT,
        artifact=artifact,
        binary=args.checker,
        origin=origin,
        store=args.store,
    )
    parent = args.store / origin.run
    (parent / "plan.json").write_text(plan.model_dump_json(indent=2))
    pointer = parent / "reference.json"
    pointer.write_text(ref.model_dump_json(indent=2))
    saved = diagnostics.DiagnosticRef.model_validate_json(pointer.read_bytes())
    record = diagnostics.reload(
        plan, saved, root=ROOT, artifact=artifact, binary=args.checker, store=args.store
    )
    print(pointer)
    selected = record.select("center_cosine")
    print(plan.policy, len(record.fields), selected.field.model_dump_json())


if __name__ == "__main__":
    main()
