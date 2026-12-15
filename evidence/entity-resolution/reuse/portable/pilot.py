"""Evaluate the numerical gate after authenticated reload, before rendering."""

import json
import os
import struct
from hashlib import sha256
from io import BytesIO
from itertools import combinations
from pathlib import Path
from statistics import median
from time import perf_counter_ns

import numpy as np
from bami.diagnostics.checker import checker_pin
from bami.diagnostics.saved_fit import FIT, ROOT, diagnostic_plan
from compare import invoke
from viper import diagnostics as d
from viper.visualization import diagnostic_svg


def permit(plan, record, anchor, path):
    # Call only on the record returned by VIPER's authenticated reload.
    if (
        record.plan != plan
        or plan.policy != "bitwise"
        or plan.metric.metric_id != "portable_cosine"
    ):
        raise ValueError("plan")
    claims = record.measurement.observations
    if claims != record.verification.observations or len(claims) != len(plan.calls):
        raise ValueError("mismatch")
    words = b"".join(struct.pack(">d", o.outcome.value) for o in claims)
    if words != b"".join(
        struct.pack(">d", o.outcome.value) for o in record.verification.observations
    ):
        raise ValueError("score bits")
    if anchor is not None:
        if anchor != (plan, words):
            raise ValueError("drift")
        return anchor
    raw = path.read_bytes()
    if plan.source.identity != FIT or sha256(raw).hexdigest() != FIT.sha256:
        raise ValueError("source")
    with np.load(BytesIO(raw)) as fit:
        keys = fit["retained_cluster_ids"].tolist()
        rows = fit["programs"]
    pairs = list(combinations(range(len(keys)), 2))
    proposed = []
    for k, ((i, j), o) in enumerate(zip(pairs, claims, strict=True)):
        if o.ordinal != k or o.binding != (("left", keys[i], i), ("right", keys[j], j)):
            raise ValueError("binding")
        proposed.append(((i, j), int.from_bytes(words[8 * k : 8 * k + 8], "big")))
    if not all(invoke(rows, proposed)[0]):
        raise ValueError("rounding")
    return plan, words


def main():
    plan, path = diagnostic_plan(
        Path(os.environ["BAMI_SAVED_RUN"]), checker_pin(), all_pairs=True
    )
    paths = {
        "root": ROOT,
        "artifact": path,
        "binary": Path(os.environ["VIPER_CHECKER"]),
        "store": Path(os.environ["OUT"]),
    }
    owners = [d.new_origin("inspect_control_programs") for _ in range(32)]
    ids = set()
    anchor = None
    steps = []
    with d.session(reuse_workers=True):
        for owner in owners:
            t = perf_counter_ns()
            ref = d.execute(plan, origin=owner, **paths)
            record = d.reload(plan, ref, **paths)
            start = perf_counter_ns()
            anchor = permit(plan, record, anchor, path)
            end = perf_counter_ns()
            svg = diagnostic_svg(record)
            steps.append([(end - start) / 1e6, (perf_counter_ns() - t) / 1e6])
            assert svg.count("data-ordinal=") == 171
            for w in (record.measurement, record.verification):
                assert w.origin == owner and w.execution not in ids
                ids.add(w.execution)
    assert len(ids) == 64 and len(anchor[1]) == 171 * 8
    # Simulate synchronized numerical substitution after the structural gate.
    one = record.measurement.observations[0]
    bad = one.model_copy(
        update={"outcome": one.outcome.model_copy(update={"value": 0.0})}
    )
    swapped = (bad, *record.measurement.observations[1:])
    forged = record.model_copy(
        update={
            k: getattr(record, k).model_copy(update={"observations": swapped})
            for k in ("measurement", "verification")
        }
    )
    for attempt, expected in [(None, "rounding"), (anchor, "drift")]:
        try:
            permit(plan, forged, attempt, path)
        except ValueError as exc:
            assert str(exc) == expected
        else:
            raise AssertionError("substituted bits accepted")
    print(
        json.dumps(
            {
                "digest": sha256(anchor[1]).hexdigest(),
                "executions": len(ids),
                "first_ms": steps[0],
                "warm_ms": [median(row[i] for row in steps[1:]) for i in range(2)],
                "steps": steps,
                "words": anchor[1].hex(),
            }
        )
    )


if __name__ == "__main__":
    main()
