"""Reproduce the private PM-05 selection and compare a candidate VIPER checker.

From the BAMI root with the handoff inputs and controller-pinned checker:
PYTHONPATH=src:$VIPER_SRC python scripts/verify_portable_acceptance.py \
    ../inputs --checker "$VIPER_CHECKER" --sha256 "$VIPER_CHECKER_SHA256"
"""

import argparse
import json
from pathlib import Path

from bami.diagnostics.portable_projection import check_viper
from bami.diagnostics.portable_selection import lean_decision, recover_panel


def main() -> None:
    """Compare the authenticated panel to both Lean and the pinned VIPER projection."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("--checker", required=True, type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()

    # 1. Recover ordered restart, candidate and gene axes from the archived fit.
    panel = recover_panel(args.inputs)
    # 2. Compare Python's buckets with Lean's full scan of each role.
    if not lean_decision(args.inputs, panel):
        raise ValueError("Lean rejected selection")
    # 3. Run VIPER project and verify_projection on the same artifact and labels.
    result = check_viper(args.inputs, args.checker, args.sha256)
    if result["panel_sha256"] != panel.fingerprint():
        raise ValueError("selection changed between checks")
    print(
        json.dumps(
            {
                "status": "local comparison only",
                "source": json.loads(panel.identity),
                "pairs": len(panel.pairs),
                "comparisons": len(panel.entries),
                "rows_13_15_5_6": dict(panel.entries)[13, 15, 5, 6],
                **result,
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
