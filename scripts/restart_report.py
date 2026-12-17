"""Recompute the restart experiment or rebuild its verified report.

python scripts/restart_report.py results --inputs "$BAMI_PORTABLE_INPUTS" --archive "$ORIGINAL"
python scripts/restart_report.py results --replay
"""

import argparse
import json
from pathlib import Path

from bami.diagnostics.portable_selection import canonical
from bami.diagnostics.restart_report import render, replay, run


def main() -> None:
    """Keep the authenticated root separate from the rendered files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--inputs", type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    path = args.root / "receipt.json"
    if args.replay:
        # 1. Read the original root and resolve the full graph from the local catalog.
        report = replay(args.root, json.loads(path.read_bytes()), export=True)
        (args.root / "report.json").write_bytes(canonical(report))
        (args.root / "report.html").write_text(render(report["views"]))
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
