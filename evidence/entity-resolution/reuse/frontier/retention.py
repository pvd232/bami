"""Check how many encoded bytes the session retains, apart from live models and IDs."""

import json
import os
from pathlib import Path

from bami.diagnostics.checker import BINARY, checker_pin
from bami.diagnostics.saved_fit import ROOT, diagnostic_plan
from viper import diagnostics as d
from viper._diagnostic_session import current

plan, path = diagnostic_plan(
    Path(os.environ["BAMI_SAVED_RUN"]), checker_pin(), "portable_cosine", all_pairs=True
)
paths = dict(root=ROOT, binary=BINARY, artifact=path, store=Path(os.environ["OUT"]))
with d.session(reuse_workers=True):
    workers = current.get().workers
    for width in (1, 2, 4, 8, 16, 32, 1):
        refs = d.execute_many(
            plan,
            origins=tuple(
                d.new_origin("inspect_control_programs") for _ in range(width)
            ),
            **paths,
        )
        assert len(workers.published) == width
        encoded = sum(map(len, workers.published))
        assert sum(r.identity.bytes for r in refs) == encoded
        print(json.dumps(dict(width=width, encoded=encoded, ids=len(workers._used))))
assert not workers.published
