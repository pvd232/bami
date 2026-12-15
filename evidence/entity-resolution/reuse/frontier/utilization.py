"""Measure total child CPU and wall time for one fresh portable checker."""

import json
import os
import resource
from time import perf_counter_ns

from dot import claims, digest, pins, source
from viper._entity_probe import Probe


def cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


for group in ((0, 1, 2, 4), (4, 2, 1, 0), (2, 0, 4, 1), (1, 4, 0, 2)):
    for threads in group:
        if threads:
            os.environ["LEAN_NUM_THREADS"] = str(threads)
        else:
            os.environ.pop("LEAN_NUM_THREADS", None)
        binary, pin = pins["candidate" if threads else "original"]
        probe = Probe(binary, pin)
        start, before = perf_counter_ns(), cpu()
        probe.portable(source, claims, 171)
        elapsed = (perf_counter_ns() - start) / 1e6
        print(
            json.dumps(
                dict(
                    threads=threads,
                    wall=elapsed,
                    cpu=1000 * (cpu() - before),
                    digest=digest,
                )
            ),
            flush=True,
        )
