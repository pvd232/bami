"""Exercise VIPER persistence and BAMI grouping with the recorded study.

Run with BAMI-study-evidence.zip. This checks recorded rational outputs through
a test execution in an in-memory store. Source-vector evaluation is separate.
"""

import csv
import json
import sqlite3
import sys
from collections import defaultdict
from contextlib import closing
from fractions import Fraction
from hashlib import sha256
from io import StringIO
from pathlib import Path
from struct import pack
from zipfile import ZipFile

from pydantic import ValidationError
from viper import ontology as o
from viper._portable_summary import Member, SummaryPlan

from bami.diagnostics.portable_selection import Key, Panel
from bami.diagnostics.restart_report import views
from bami.diagnostics.restart_scores import FIELDS, projections, summarize
from bami.diagnostics.scientific import questions


def check_study(path: Path) -> None:
    """Read the published tables and verify every occurrence and selected field."""
    if not __debug__:
        raise RuntimeError("This test requires Python assertions.")

    with ZipFile(path) as archive:
        manifest = json.loads(archive.read("tables/manifest.json"))
        assert tuple(manifest["field_order"]) == FIELDS

        def rows(name: str) -> list[dict[str, str]]:
            raw = archive.read(f"tables/{name}.csv")
            assert sha256(raw).hexdigest() == manifest["tables"][name + ".csv"]
            return list(csv.DictReader(StringIO(raw.decode())))

        comparisons = rows("comparisons")
        summaries = (rows("pairs"), rows("omit_one"))

    def key(row: dict[str, str]) -> Key:
        return int(row["a"]), int(row["b"]), int(row["r"]), int(row["s"])

    assert len(comparisons) == len({key(row) for row in comparisons}) == 1978
    # Only membership and ordering are needed at this boundary.
    panel = Panel(
        sha256(path.read_bytes()).hexdigest(),
        (),
        (),
        (),
        (),
        tuple(
            (
                key(row),
                tuple(
                    tuple(map(int, row["rows_" + role].split()))
                    for role in ("a_r", "b_r", "a_s", "b_s")
                ),
            )
            for row in comparisons
        ),
    )
    with closing(sqlite3.connect(":memory:")) as db:
        store = o.Records(db, initialize=True)
        definition = store.publish(
            o.Definition(
                purpose="metric",
                implementation=sha256(Path(__file__).read_bytes()).hexdigest(),
                inputs=("recorded",),
                outputs=FIELDS,
            )
        )
        refs: dict[Key, o.ArtifactRef[o.MetricResult]] = {}
        exact: dict[o.ArtifactRef, tuple[str, Fraction]] = {}
        expected: dict[o.ArtifactRef, tuple[tuple[str, int], ...]] = {}
        scores = []
        for row in comparisons:
            # This operation rounds each recorded fraction once. Each record
            # gets its own input and execution in a disposable test catalog.
            source = store.publish(
                o.Data(format="recorded fractions", content=repr(row).encode())
            )
            call = o.Application(
                definition=definition, arguments=(("recorded", source),)
            )
            assignment = store.issue(o.Assignment(scope=row["id"], calls=(call,)))
            execution = store.start(
                o.Execution(assignment=assignment, starts=("test-" + row["id"],))
            )
            values = tuple(Fraction(row[f + "_exact"]) for f in FIELDS)
            scores.append((key(row), values))
            ac, bd, ad, bc, same, swapped, gap = values
            assert same == (ac + bd) / 2 and swapped == (ad + bc) / 2
            assert gap == same - swapped
            fields = tuple(
                (f, int.from_bytes(pack(">d", float(q)), "big"))
                for f, q in zip(FIELDS, values, strict=True)
            )
            ref = store.complete(
                o.MetricResult(producer=execution.select(0), fields=fields)
            )
            refs[key(row)] = ref
            exact[ref] = row["id"], gap
            expected[ref] = tuple((f, int(row[f + "_bits"], 16)) for f in FIELDS)
        db.commit()

        # A second reader must resolve the original named values from SQLite.
        reader = o.Records(db)
        for ref, outputs in expected.items():
            assert reader.read(ref, o.MetricResult).fields == outputs
            for field, bits in outputs:
                assert reader.resolve(ref.select(field)) == bits

        # These encodings must match both pinned, independently produced files.
        streams = projections(tuple(scores), panel.entries)
        groups_by_name = summarize(tuple(scores))
        assert len(groups_by_name) == 64
        displayed = views(
            tuple(scores),
            groups_by_name,
            tuple(
                (str(i), ref.select(FIELDS[-1])) for i, ref in enumerate(refs.values())
            ),
        )
        assert displayed["overview"]["rate"] == "41/1978"
        assert len(displayed["reversals"]) == 41
        for reversal in displayed["reversals"]:
            idx = reversal["position"]
            item, fields = scores[idx]
            assert reversal["key"] == item and fields[-1] < 0
            assert reversal["citation"] == refs[item].select(FIELDS[-1]).model_dump()
        for name, data in streams.items():
            print(name, sha256(data).hexdigest())

        for (policy, observations), reference in zip(
            questions(panel, refs), summaries, strict=True
        ):
            groups = defaultdict(list)
            for item in observations:
                assert item.metric_id in exact
                _, gap = exact[item.metric_id]
                decision = (
                    "excluded"
                    if item.exclusion
                    else "reversal"
                    if gap < 0
                    else "tie"
                    if gap == 0
                    else "positive"
                )
                groups[item.group].append(
                    Member(
                        observation=item,
                        address=item.metric_id.select(policy.field),
                        decision=decision,
                    )
                )
            assert len(reference) == len(groups)
            assert set(groups) == {r["group"] for r in reference}
            for record in reference:
                group = record["group"]
                members = tuple(groups[group])
                selection = SummaryPlan(diagnostic=policy, group=group, members=members)
                kept = [
                    exact[m.observation.metric_id]
                    for m in selection.members
                    if m.decision != "excluded"
                ]
                assert [i for i, _ in kept] == record["record_ids"].split()
                if "excluded_ids" in record:
                    assert [
                        exact[m.observation.metric_id][0]
                        for m in members
                        if m.decision == "excluded"
                    ] == record["excluded_ids"].split()
                gaps = [q for _, q in kept]
                assert len(gaps) == int(record["n"])
                assert sum(gaps, Fraction()) / len(gaps) == Fraction(record["mean"])
                assert Fraction(sum(q < 0 for q in gaps), len(gaps)) == Fraction(
                    record["fraction"]
                )
                assert gaps.count(0) == int(record["ties"])
            first = observations[0]
            assert first.metric_id is not None
            wrong = Member(
                observation=first,
                address=first.metric_id.select("swapped"),
                decision="excluded" if first.exclusion else "positive",
            )
            try:
                SummaryPlan(diagnostic=policy, group=first.group, members=(wrong,))
            except ValidationError as exc:
                assert "different metric field" in str(exc)
            else:
                raise AssertionError("accepted unrelated field")
        try:
            questions(panel, {k: ref.select("same") for k, ref in refs.items()})
        except ValueError as exc:
            assert "whole metric" in str(exc)
        else:
            raise AssertionError("accepted field instead of owner")
        gaps = [q for _, q in exact.values()]
        print(
            f"{len(refs)} comparisons, {len(expected) * len(FIELDS)} binary64 fields, "
            f"{len(summaries[0])} pairs, {len(summaries[1])} omissions, "
            f"{sum(q < 0 for q in gaps)} reversals, {gaps.count(0)} ties"
        )


if __name__ == "__main__":
    check_study(Path(sys.argv[1]))
