"""Locate first-request costs with timing marks in a disposable copy of the worker."""

import contextlib
import io
import json
import os
import shutil
import tempfile
from pathlib import Path
from time import perf_counter_ns as now

import breadth
from viper import _diagnostic_session as session
from viper._verification import diagnostic as verify

WORKER = Path("viper/_workers/diagnostic.py")
TIMES = {}


def watch(owner, name):
    """Keep only the first call. Parent and child clocks share the host epoch."""
    original = getattr(owner, name)

    def timed(*args, **kwargs):
        start = now()
        value = original(*args, **kwargs)
        TIMES.setdefault(name, (start, now()))
        return value

    setattr(owner, name, timed)


def mark(text, token, code):
    assert text.count(token) == 1
    return text.replace(token, code + "\n" + token)


def instrument(src, folder):
    shutil.copytree(src / "viper", folder / "viper")
    path = folder / WORKER
    text = path.read_text()
    text = mark(
        text,
        "import inspect",
        "from time import perf_counter_ns as now\n_module_start = now()",
    )
    text = mark(text, "    first = Job.model_validate_json", "    start = now()")
    text = mark(text, "    ready = _initialize(first)", "    decoded = now()")
    text = mark(text, "    initial = _score(first, ready)", "    ready_at = now()")
    text = mark(
        text,
        "    sys.stdout.buffer.write(executions_json.dump_json(initial)",
        "    scored = now()",
    )
    text = mark(
        text,
        "    del initial",
        """    import os
    from pathlib import Path
    marks = (_module_start, start, decoded, ready_at, scored, now())
    (Path(os.environ["MARKS"]) / first.purpose).write_text(" ".join(map(str, marks)))""",
    )
    path.write_text(text)


def main():
    watch(session.Workers, "run")
    watch(verify, "_certify_cosine")
    watch(verify, "verify_records")
    watch(verify.Probe, "portable")
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        src = Path(os.environ["VIPER"]) / "src"
        instrument(src, folder)
        os.environ["MARKS"] = directory
        os.environ["PYTHONPATH"] = os.pathsep.join(
            (directory, os.environ["PYTHONPATH"])
        )
        with contextlib.redirect_stdout(io.StringIO()) as out:
            breadth.main("portable_cosine")
        result = json.loads(out.getvalue())
        assert result["words"] == 10944
        phases = ("launch", "imports", "decode", "initialize", "score", "send", "tail")
        workers = {}
        a, b = TIMES["run"]
        for purpose in ("measurement", "verification"):
            trace = list(map(int, (folder / purpose).read_text().split()))
            t = [a, *trace, b]
            assert t == sorted(t)
            workers[purpose] = dict(
                zip(phases, [(y - x) / 1e6 for x, y in zip(t, t[1:])], strict=True)
            )
        assert TIMES["run"][1] <= TIMES["verify_records"][0]
        assert (
            TIMES["verify_records"][0]
            <= TIMES["portable"][0]
            < TIMES["portable"][1]
            <= TIMES["verify_records"][1]
        )
        print(
            json.dumps(
                dict(
                    host=result["host"],
                    digest=result["digest"],
                    total=result["steps"][0][-1],
                    ms={k: (end - start) / 1e6 for k, (start, end) in TIMES.items()},
                    workers=workers,
                )
            )
        )


if __name__ == "__main__":
    main()
