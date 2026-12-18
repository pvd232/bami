"""Compare a fresh, replayed run to the pinned pre-reduction restart report.

python scripts/check_restart_parity.py results/baseline results/current

Extract the pinned report archive into results/baseline. Generate results/current
with scripts/restart_report.py and run its --replay command before comparing.
The report README records the two archives and their hashes.
"""

import argparse
import json
from pathlib import Path

from bami.diagnostics.restart_parity import check

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    print(json.dumps(check(args.baseline, args.candidate), indent=2, sort_keys=True))
