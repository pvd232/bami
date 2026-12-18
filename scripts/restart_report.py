"""Run the restart experiment, rebuild its report or check the saved files.

python scripts/restart_report.py results --inputs "$BAMI_PORTABLE_INPUTS" --archive "$ORIGINAL"
python scripts/restart_report.py results --replay
python scripts/restart_report.py results --verify

Use the inputs directory and diagnostics.bin from the pinned restart study.
The first command records the receipt. Replay writes the four report files.
"""

import argparse
import json
from pathlib import Path

from viper.ontology import PublicationError

from bami.diagnostics.restart_panel import canonical
from bami.diagnostics.restart_report import replay, run


def main() -> None:
    """Keep the authenticated root separate from the rendered files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--inputs", type=Path)
    parser.add_argument("--archive", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--replay", action="store_true", help="rebuild all four outputs")
    mode.add_argument(
        "--verify", action="store_true", help="check saved outputs without writing"
    )
    args = parser.parse_args()
    path = args.root / "receipt.json"
    if args.replay or args.verify:
        # 1. Replay the saved VIPER batch and compare or rebuild every derived file.
        if args.inputs or args.archive:
            parser.error("use --inputs and --archive only for a fresh run")
        try:
            report = replay(
                args.root,
                json.loads(path.read_bytes()),
                outputs="verify" if args.verify else "write",
            )
        except (OSError, ValueError, PublicationError) as error:
            parser.error(str(error))
        if args.verify:
            print("Verified both numerical streams, report.json and report.html.")
        print(report["views"]["overview"])
    else:
        # 2. Launch VIPER and Lean, compare each result, then publish one report.
        if not args.inputs or not args.archive:
            parser.error("supply --inputs and --archive")
        if path.exists():
            parser.error("choose a fresh directory or use --replay")
        receipt = run(
            args.inputs,
            args.archive,
            args.root,
            Path("lean/.lake/build/bin/restartScores"),
        )
        path.write_bytes(canonical(receipt))
        print(receipt)


if __name__ == "__main__":
    main()
