"""Time one frozen plan on the saved fit. Run in an isolated CPU process."""

import json
import os
import sys
from contextlib import nullcontext
from itertools import combinations
from pathlib import Path
from statistics import median
from time import perf_counter_ns

import numpy as np
from bami.diagnostics.saved_fit import ROOT, diagnostic_plan
from viper import diagnostics as d
from viper._diagnostic import Authorization, Job, digest
from viper._workers.diagnostic import _initialize
from viper.references import FileIdentity


def timed(fn, count=1):
    start = perf_counter_ns()
    for _ in range(count):
        result = fn()
    return (perf_counter_ns() - start) / (1e6 * count), result


def main():
    previous = sys.argv[1] == "previous"
    folder = Path(os.environ["BAMI_SAVED_RUN"])
    binary = Path(os.environ["VIPER_CHECKER"])
    checker = FileIdentity.from_bytes(binary.read_bytes())
    plan, path = diagnostic_plan(folder, checker, all_pairs=True)
    store = Path(os.environ["OUT"]) / sys.argv[1]
    common = {"root": ROOT, "artifact": path, "binary": binary, "store": store}
    with np.load(path) as fit:
        weights = fit["programs"]
    pairs = list(combinations(range(len(weights)), 2))

    def scalar(i, j):
        x, y = weights[i].astype(np.float64), weights[j].astype(np.float64)
        return float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y)))

    reference = [scalar(*p) for p in pairs]
    assert len(reference) == len(plan.calls) == 171

    def parity(actual):
        assert (
            np.array(actual, dtype="<f8").tobytes()
            == np.array(reference, dtype="<f8").tobytes()
        )

    def execute():
        return d.execute(
            plan, origin=d.new_origin("inspect_control_programs"), **common
        )

    samples = {}

    def add(label, ms):
        samples.setdefault(label, []).append(round(ms, 6))

    if not previous:
        from viper.visualization import diagnostic_svg

        vectors = list(weights.astype(np.float64))
        norms = [float(np.linalg.norm(x)) for x in vectors]

        def prepared(i, j):
            return float(np.dot(vectors[i], vectors[j]) / (norms[i] * norms[j]))

        job = Job(
            root=ROOT,
            path=path,
            binary=binary,
            plan=plan,
            purpose="measurement",
            authorization=Authorization(
                origin=d.new_origin("benchmark"),
                plan=digest(plan),
                measurement="a" * 32,
                verification="b" * 32,
            ),
        )
        with d.session():
            for j in range(10):
                elapsed, loaded = timed(lambda: _initialize(job))
                add(
                    "single_first_initialization"
                    if j == 0
                    else "worker_initialization_pinned",
                    elapsed,
                )
        calls = [loaded[item.request] for item in plan.calls]
        variants = [
            ("direct_numpy", lambda: [scalar(i, j) for i, j in pairs]),
            ("prepared_numpy", lambda: [prepared(i, j) for i, j in pairs]),
            ("prepared_metric", lambda: [c.function(*c.args) for c in calls]),
            ("prepared_with_outcome", lambda: [c.invoke().value for c in calls]),
        ]
        for _, fn in variants:
            parity(fn())
        for i in range(12):
            for name, fn in variants[i % 4 :] + variants[: i % 4]:
                ms, scores = timed(fn, 40)
                parity(scores)
                add(name, ms)

    for _ in range(3 if previous else 7):
        with nullcontext() if previous else d.session():
            ms, owner = timed(execute)
            add("execute", ms)
            elapsed, record = timed(lambda owner=owner: d.reload(plan, owner, **common))
            add("reload", elapsed)
        add("execute_reload", ms + elapsed)
        for side in (record.measurement, record.verification):
            parity([x.outcome.value for x in side.observations])
        if not previous:
            chart, svg = timed(lambda record=record: diagnostic_svg(record))
            assert svg.count("data-ordinal=") == len(pairs)
            add("svg", chart)
            add("execute_reload_svg", ms + elapsed + chart)
        print(
            json.dumps({"run": owner.authorization.origin.run, "execute": ms}),
            file=sys.stderr,
            flush=True,
        )
    print(
        json.dumps(
            {
                "ms": {k: median(v) for k, v in samples.items()},
                "samples": samples,
                "pairs": len(pairs),
                "checker": checker.sha256,
                "runtime": plan.runtime.model_dump(),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
