# Provisional report from the reopened fixed panel

Use BAMI fbf19ea for the retained panel and VIPER 4f6d2b1c. The comparison receipt, data and tool identities are recorded in [PB-04](../W3-PB-04/README.md). Use the same environment variables for this example. Set DEST to a fresh private directory.

```python
import os
from pathlib import Path

from bami.diagnostics.portable_report import build

build(
    Path(os.environ["BAMI_PORTABLE_INPUTS"]),
    Path(os.environ["BAMI_PORTABLE_RECORDS"]),
    os.environ["BAMI_PORTABLE_RECEIPT"],
    Path(os.environ["CHECKER"]),
    Path(os.environ["PROBE"]),
    Path(os.environ["DEST"]),
)
```

The raw comparison table retains the exact score, binary64 word, source row addresses, sign and status. Each record ID identifies one source line under the pinned oracle digest. Joining on that ID preserves distinct comparisons even for repeated numerical values. Each ordered membership list names that same field. Each omission excludes a comparison exactly when its restart number equals either endpoint. Bin membership uses left-closed and right-open intervals. Center cosine has a separate source index.

Each of the 64 panel, pair and omission summaries passed the Lean summary executable. The other 612 pair-by-omission subsets were checked by exact Python and a separate endpoint-degree calculation. For every selected pair each omission left a positive mean gap. Fifteen pairs had reversals. Four retained a reversal after every single omission. These are descriptive findings on the saved panel.

Two independent builds of the eight CSVs and their manifest matched byte for byte. The isolated standard-library check reproduced the full oracle digest from the exported comparison fields. Seven local report tests passed including altered bins, point identity and native labels. Formatting, Ruff, documentation and Pyrefly passed. Run `python -m pytest tests/programs/test_portable_report.py`. In lean, run `lake build Bami.Certification.Report`, `lake env leanchecker -v Bami.Certification.Report` and `lake env lean VerifyAxioms.lean`. The proofs cover ordered projection, exact interval membership and rejection of changed modeled points.

These are offline study records. The shared VIPER registry, final scientific result IDs, full report correspondence, independent host replication and cross-package receipts remain separate acceptance work. BAMI-PM-09 and REPORT-01 stay open. The raw data, generated tables, draft and figures stay outside this Git tree.

## One-command reproduction

The example in [restart_study.py](../../../scripts/restart_study.py) runs the offline path. It requires the externally recorded receipt and executable digests. The explicit fresh mode initializes new evidence in an unused directory. The Mac offline command reproduced the original manifest. Three targeted checks rejected a changed receipt, a different executable digest and an occupied destination. The original launcher produced the live measurements. The new fresh-mode wrapper awaits the second host.

The cross-host comparison target is the SHA-256 of canonical JSON for the manifest's tables mapping, `0e28343db6cc1b2000ce15f9864b10798234768c663891b85522a3d5f1a35dd5`. This includes all eight artifact digests. Execution-specific receipts and tool identities remain distinct. Equal tables support numerical agreement only.
