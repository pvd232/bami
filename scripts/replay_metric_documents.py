"""Create and verify a transferable pair of synthetic measurement documents.

From the BAMI root with the VIPER source preview on PYTHONPATH, run
    python scripts/replay_metric_documents.py create /tmp/preview
    python scripts/replay_metric_documents.py verify /tmp/preview

Use an empty directory for creation. Copy the entire workspace, including the
sealed run, .git, and .viper, to the reader before verification.
Each machine uses its own VIPER compiler and the same BAMI declarations.
"""

import argparse
import hashlib
import json
from contextlib import chdir
from fractions import Fraction
from pathlib import Path

from viper import diagnostics, metrics, publication
from viper import ontology as o
from viper.catalog import Catalog

from bami.diagnostics.cell_retention import cell_retention
from bami.diagnostics.population_rate import population_rate

METRICS = {"retention": cell_retention, "rate": population_rate}


def create(root: Path) -> None:
    """Store both synthetic measurements and verify their generated HTML."""
    from bami.diagnostics.synthetic import record

    root.mkdir(parents=True, exist_ok=True)
    record(root)
    render(root)


def render(root: Path) -> None:
    """Generate documents only from the completed stage's recorded results."""
    plans = metrics.compile_many(*METRICS.values())
    with chdir(root):
        entries = Catalog().measurements().items
        by_id = {item.metric_id: item.citation for item in entries}
        if len(entries) != len(METRICS) or len(by_id) != len(entries):
            raise ValueError("expected one recording per computation")
        refs = {name: by_id[fn.__name__] for name, fn in METRICS.items()}

        # Generate each document from the stored result. Transfer only the
        # references in the index so the reader must recover the original evidence.
        for name, fn in METRICS.items():
            result = metrics.load(refs[name])
            content = publication.document(computation=fn, result=result)
            Path(f"{name}.html").write_bytes(content)
        Path("results.json").write_text(
            json.dumps({k: ref.digest for k, ref in refs.items()}, indent=2) + "\n"
        )
    # Reopen the saved evidence using the checker identities from this batch.
    _verify(root, tuple(plan.checker for plan in plans))


def _receipt(result: o.Result, content: bytes, local: str) -> None:
    """Check that another host retained its own verdict alongside the writer's."""
    with diagnostics.read_batch() as records:
        owner = o.ArtifactRef(digest=result.producer.digest)
        (writing_check,) = records.checks(owner)
        original = records.read(writing_check, o.VerificationResult)
        call = records.read(original.producer, o.Application)
        writer = records.read(call.definition, o.Definition).implementation
        if writer == local:
            return
        checks = records.checks(result.ref)
        if not checks:
            raise ValueError("missing reader verification")
        verdict = records.read(checks[-1], o.VerificationResult)
        replay = records.read(verdict.producer, o.Application)
        evidence = records.read(dict(replay.arguments)["evidence"], o.Data)
        if (
            records.read(replay.definition, o.Definition).implementation != local
            or dict(replay.arguments)["subject"] != result.ref
            or verdict.fields.decision != "passed"
            or evidence.format != "viper/document-replay/1"
            or json.loads(evidence.content)
            != {
                "origin_checker": writer,
                "origin_verification": writing_check.digest,
                "document_sha256": hashlib.sha256(content).hexdigest(),
            }
        ):
            raise ValueError(
                "reader verification differs from the transferred document"
            )
        print(
            f"Cross-host replay {writer[:12]} → {local[:12]} recorded as {checks[-1].digest}"
        )


def verify(root: Path) -> None:
    """Verify each document against its original occurrence on this machine."""
    # Compile the reader's own declarations to identify the local checkers.
    plans = metrics.compile_many(*METRICS.values())
    _verify(root, tuple(plan.checker for plan in plans))


def _verify(root: Path, checkers: tuple[str, ...]) -> None:
    with chdir(root):
        # 1. Resolve the transfer index using the expected functions in this source.
        index = json.loads(Path("results.json").read_bytes())
        if not isinstance(index, dict) or set(index) != set(METRICS):
            raise ValueError("expected the retention and rate measurements")

        # 2. Reload both original results and verify every byte of each document.
        for (name, fn), local in zip(METRICS.items(), checkers, strict=True):
            result = metrics.load(o.ArtifactRef(digest=index[name]))
            content = Path(f"{name}.html").read_bytes()
            publication.verify(content, computation=fn, result=result)
            expected = (
                (Fraction(2, 3), Fraction(1, 3))
                if name == "retention"
                else (Fraction(2, 3),)
            )
            if tuple(result.exact(k) for k, _ in result.fields) != expected:
                raise ValueError(f"unexpected synthetic values for {name}")
            # 3. A new checker records its own receipt while preserving the original.
            _receipt(result, content, local)
            print(f"Verified {name}.html against {result.ref.digest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("create", "verify"))
    parser.add_argument("workspace", type=Path)
    args = parser.parse_args()
    if args.command == "create":
        create(args.workspace)
    else:
        verify(args.workspace)
