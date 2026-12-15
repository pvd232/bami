"""Run from the project venv with tests.test_portable_cosine available."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from viper import _subprocess as subprocess
from viper import diagnostics as d

if len(sys.argv) > 1:
    import torch
    from bami.diagnostics.portable_cosine import _vector

    assert torch.set_flush_denormal(True)
    bits = np.array([1, 0, 0], dtype="<u4")
    tiny = bits.view("<f4")
    assert _vector(tiny.tobytes()) == ((1, 0, 0), 1)
    print("old float any", bool(tiny.any()), "integer", bool((bits & 0x7FFFFFFF).any()))
    saved, reference, names = json.load(sys.stdin)
    record = d.reload(
        d.DiagnosticPlan.model_validate_json(saved),
        d.DiagnosticRef.model_validate_json(reference),
        **{key: Path(value) for key, value in names.items()},
    )
    assert [item.outcome.value for item in record.fields] == [1.0, -1.0, 0.0, None, 0.6]
    print("fresh process accepted original under FTZ/DAZ")
else:
    from tests.test_portable_cosine import _plan

    with TemporaryDirectory() as folder:
        plan, paths = _plan(Path(folder))
        ref = d.execute(plan, origin=d.new_origin("cosine"), **paths)
        subprocess.run(
            [sys.executable, __file__, "flush"],
            input=json.dumps(
                (plan.model_dump_json(), ref.model_dump_json(), paths), default=str
            ).encode(),
            check=True,
        )
