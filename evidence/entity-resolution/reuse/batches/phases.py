"""Attribute worker latency in a separate instrumented run on Linux."""

import json
import os
import sys
from pathlib import Path
from time import perf_counter_ns as now


def child():
    start = now()
    from viper._workers import diagnostic as worker

    loaded = now()
    job = worker.Job.model_validate_json(sys.stdin.buffer.read())
    parsed = now()
    spans = {}

    def trace(owner, name):
        original = getattr(owner, name)

        def measured(*args, **kwargs):
            before = now()
            result = original(*args, **kwargs)
            assert name not in spans
            spans[name] = (now() - before) / 1e6
            return result

        setattr(owner, name, measured)

    trace(worker.EntityWorker, "certify")
    trace(worker, "validate_assignments")
    trace(worker, "_initialize")
    reports = worker.execute(job)
    executed = now()
    reply = worker.executions_json.dump_json(reports)
    encoded = now()
    spans.update(
        imports=(loaded - start) / 1e6,
        read_job=(parsed - loaded) / 1e6,
        observations=(executed - parsed) / 1e6 - spans["_initialize"],
        encode=(encoded - executed) / 1e6,
    )
    print(json.dumps(spans), file=sys.stderr)
    sys.stdout.buffer.write(reply)


def profile():
    from bami.diagnostics.saved_fit import ROOT, diagnostic_plan
    from viper import _subprocess
    from viper import diagnostics as d
    from viper.references import FileIdentity

    binary = Path(os.environ["VIPER_CHECKER"])
    pin = FileIdentity.from_bytes(binary.read_bytes())
    assert pin.sha256 == os.environ["APPROVED_CHECKER_SHA256"]
    plan, path = diagnostic_plan(
        Path(os.environ["BAMI_SAVED_RUN"]), pin, "bitwise", all_pairs=True
    )
    for trial in range(4):
        for n in (1, 32) if trial % 2 == 0 else (32, 1):
            samples = {}

            def dispatch(job, samples=samples):
                request = d.canonical_json_bytes(job)
                start = now()
                result = _subprocess.run(
                    [sys.executable, __file__, "child"],
                    input=request,
                    capture_output=True,
                    check=True,
                    timeout=300,
                )
                end = now()
                rows = d.executions_json.validate_json(result.stdout)
                sample = json.loads(result.stderr)
                sample.update(
                    child_wall=(end - start) / 1e6, decode=(now() - end) / 1e6
                )
                samples[job.purpose] = sample
                return rows

            with d.session():
                d._dispatch = dispatch
                common = {
                    "root": ROOT,
                    "artifact": path,
                    "binary": binary,
                    "store": Path(os.environ["OUT"]) / "phases",
                }
                owners = tuple(
                    d.new_origin("inspect_control_programs") for _ in range(n)
                )
                started = now()
                refs = d.execute_many(plan, origins=owners, **common)
                published = now()
                records = d.reload_many(plan, refs, **common)
                reloaded = now()
                assert len(records) == n and len(samples) == 2
                assert all(len(r.measurement.observations) == 171 for r in records)
                print(
                    json.dumps(
                        {
                            "trial": trial,
                            "owners": n,
                            "workers": samples,
                            "execute": (published - started) / 1e6,
                            "reload": (reloaded - published) / 1e6,
                        }
                    ),
                    flush=True,
                )


if __name__ == "__main__":
    child() if len(sys.argv) > 1 else profile()
