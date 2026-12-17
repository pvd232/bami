"""Bind a restart experiment to two worker starts, its ordered results and views."""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from viper import ontology as o
from viper.storage import ArtifactStore

from .portable_selection import (
    Entry,
    Panel,
    canonical,
    digest,
    lean_decision,
    recover_panel,
)
from .restart_scores import (
    ARCHIVE,
    FIELDS,
    FIT_PANEL,
    Scores,
    Summary,
    bits,
    compare,
    evaluate,
    projections,
    summarize,
)
from .scientific import HOLDOUT, PAIR

type Bindings = tuple[tuple[str, o.ArtifactRef[Any, Any]], ...]
GUARANTEE = "Exact restart comparison against independent Lean evaluation and the pinned packed archive"
VIEWS = ("overview", "program pairs", "omitted restarts", "reversals")
METRIC = o.Definition(
    purpose="metric",
    implementation=digest(
        canonical(
            [
                "restart-v1",
                "mean by label and restart",
                "four dot products",
                "matched and swapped means",
                "unrounded difference",
                "nearest binary64 ties to even",
                FIELDS,
            ]
        )
    ),
    inputs=("fit", "comparison"),
    outputs=FIELDS,
)
DIAGNOSTIC = digest(
    canonical(
        [
            PAIR.model_dump(),
            HOLDOUT.model_dump(),
            "all, pairs, omissions",
            "population variance",
        ]
    )
)
PRESENTATION = digest(
    canonical(
        ["restart-v1", VIEWS, "gap ascending, original position breaks ties", GUARANTEE]
    )
)


def catalog(root: Path) -> o.Catalog:
    """Keep records in the workspace registry, including the evidence for replay."""
    return o.Catalog(ArtifactStore(root).registry)


def _data(kind: str, value: Any) -> o.Data:
    return o.Data(format=f"bami/{kind}/1", content=canonical(value))


def _call(
    records: o.Records,
    purpose: Literal["verification", "diagnostic", "report"],
    implementation: str,
    args: Bindings,
    outputs: tuple[str, ...],
) -> o.ArtifactRef[Any, Any]:
    definition = records.publish(
        o.Definition(
            purpose=purpose,
            implementation=implementation,
            inputs=tuple(k for k, _ in args),
            outputs=outputs,
        )
    )
    assignment = records.issue(
        o.Assignment(
            scope=uuid4().hex,
            calls=(o.Application(definition=definition, arguments=args),),
        )
    )
    return records.start(
        o.Execution(assignment=assignment, starts=(uuid4().hex,))
    ).select(0)


def _prepare(store: o.Catalog, panel: Panel, scope: str) -> o.ArtifactRef[Any, Any]:
    with store.transaction(write=True) as r:
        metric = r.publish(METRIC)
        fit = r.publish(_data("fit", [FIT_PANEL, json.loads(panel.identity)]))
        calls = tuple(
            o.Application(
                definition=metric,
                arguments=(
                    ("fit", fit),
                    ("comparison", r.publish(_data("comparison", entry))),
                ),
            )
            for entry in panel.entries
        )
        return r.issue(o.Assignment(scope=scope, calls=calls))


def _group(g: Summary) -> dict[str, Any]:
    name, ix, neg, ties, mean, var = g
    return {
        "name": name,
        "eligible": len(ix),
        "reversals": neg,
        "ties": ties,
        "rate": str(Fraction(neg, len(ix))),
        "mean": str(mean),
        "variance": str(var),
    }


def views(
    scores: Scores, groups: tuple[Summary, ...], gaps: Bindings
) -> dict[str, Any]:
    """Make a table and chart from the same ordered selections, retaining exact values."""
    total, *rest = map(_group, groups)
    order = sorted(range(len(scores)), key=lambda i: scores[i][1][-1])
    reverse = [
        {
            "position": i,
            "key": scores[i][0],
            "gap": str(scores[i][1][-1]),
            "citation": gaps[i][1].model_dump(),
        }
        for i in order
        if scores[i][1][-1] < 0
    ]
    return dict(
        zip(
            VIEWS,
            [dict(total, guarantee=GUARANTEE), rest[:-12], rest[-12:], reverse],
            strict=True,
        )
    )


def render(view: dict[str, Any]) -> str:
    """Display the denominator, each group and every reversal in a self-contained page."""
    total, pairs, omits, rows = (view[k] for k in VIEWS)
    title = "Restart separation"
    parts = [
        f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>{title}</title>
    <style>body{{margin:3rem auto;padding:0 1rem;max-width:920px;font:16px system-ui;color:#14293d}}
    h1{{font-size:2.4rem;margin-bottom:0}}h2{{margin-top:2em}}small{{color:#476274}}
    table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}
    th,td{{text-align:right;padding:.35em;border-bottom:1px solid #dae4e7}}
    th:first-child,td:first-child{{text-align:left}}strong{{font-size:2rem;color:#096d67}}
    td i{{display:block;background:#b45239;height:12px}}a{{color:#096d67}}</style>
    <h1>{title}</h1><p><small>{total["guarantee"]}</small></p>
    <strong>{total["reversals"]} of {total["eligible"]:,} comparisons</strong>
    favored the swapped assignment ({float(Fraction(total["rate"])):.2%}).
    <p>Each comparison uses two shared restarts for a pair of programs.
    A reversal means the swapped mean exceeds the matched mean.
    The comparisons reuse programs and restarts. The rate describes this panel.</p>
    <p>Mean gap {float(Fraction(total["mean"])):.8f} · {total["ties"]} ties ·
    <a href="report.json">Exact values and citations</a></p>
    <h2>Reversals by gap</h2><p>Bars show the magnitude of each negative gap.
    Position is the original zero-based comparison index.</p>
    <table><tr><th>Programs</th><th>Restarts</th><th>Position</th><th>Gap</th><th style="width:36%">Magnitude</th></tr>"""
    ]
    peak = max((-Fraction(r["gap"]) for r in rows), default=Fraction(1))
    for row in rows:
        a, b, r, s = row["key"]
        gap = Fraction(row["gap"])
        parts.append(
            f'<tr><td>{a}/{b}</td><td>{r}/{s}</td><td>{row["position"]}</td><td>{float(gap):.8f}</td><td><i style="width:{float(-gap / peak):.5%}"></i></td></tr>'
        )
    parts.append("</table>")
    for heading, series in (("Omit one restart", omits), ("By program pair", pairs)):
        parts.append(
            f"<h2>{heading}</h2><table><tr><th>Group</th><th>Eligible</th><th>Reversals</th><th>Rate</th><th>Mean gap</th><th>Variance</th></tr>"
        )
        for g in series:
            parts.append(
                f"<tr><td>{g['name']}</td><td>{g['eligible']}</td><td>{g['reversals']}</td><td>{float(Fraction(g['rate'])):.2%}</td><td>{float(Fraction(g['mean'])):.7f}</td><td>{float(Fraction(g['variance'])):.7f}</td></tr>"
            )
        parts.append("</table>")
    return "\n".join(parts) + "</html>\n"


def _words(row: tuple[Fraction, ...]) -> tuple[tuple[str, int], ...]:
    return tuple(zip(FIELDS, map(bits, row), strict=True))


def _exact(scores: Scores) -> o.Data:
    return _data("exact", [(key, list(map(str, row))) for key, row in scores])


def run(inputs: Path, archive: Path, root: Path, checker: Path) -> dict[str, Any]:
    """Issue before dispatch and publish all dependent results in one transaction."""
    panel = recover_panel(inputs)
    if panel.fingerprint() != FIT_PANEL or not lean_decision(inputs, panel):
        raise ValueError("unauthorized restart selection")
    root.mkdir(exist_ok=True, parents=True)
    store = catalog(root)
    a = _prepare(store, panel, uuid4().hex)
    with store.transaction(write=True) as r:
        execution = r.start(
            o.Execution(assignment=a, starts=(uuid4().hex, uuid4().hex))
        )
    checker_digest = digest(checker.read_bytes())
    scores = evaluate(inputs, panel, checker, execution.digest)
    groups = summarize(scores)
    parity = compare(scores, groups, archive, inputs)
    projections(scores, panel.entries)
    if digest(checker.read_bytes()) != checker_digest:
        raise ValueError("checker changed")
    with store.transaction(write=True) as r:
        metrics = tuple(
            r.complete(o.MetricResult(producer=execution.select(i), fields=_words(row)))
            for i, (_, row) in enumerate(scores)
        )
        gaps = tuple(
            ("/".join(map(str, k)), ref.select(FIELDS[-1]))
            for (k, _), ref in zip(scores, metrics, strict=True)
        )
        exact = r.publish(_exact(scores))
        scope = r.publish(_data("scope", [FIT_PANEL, GUARANTEE, ARCHIVE, parity]))
        check = _call(
            r,
            "verification",
            checker_digest,
            (("subject", execution), ("scope", scope), ("evidence", exact)),
            ("verdict",),
        )
        verdict = r.complete(
            o.VerificationResult(
                producer=check, fields=o.Verdict(decision="passed", reason=GUARANTEE)
            )
        )
        r.link_check(execution, verdict)
        selection = _call(
            r,
            "diagnostic",
            DIAGNOSTIC,
            (("verification", verdict), *gaps),
            tuple(g[0] for g in groups),
        )
        diagnostic = r.complete(
            o.ReferenceResult(
                producer=selection,
                fields=tuple(
                    (g[0], r.publish(_data("summary", [_group(g), g[1]])))
                    for g in groups
                ),
            )
        )
        show = _call(r, "report", PRESENTATION, (("diagnostic", diagnostic),), VIEWS)
        display = views(scores, groups, gaps)
        report = r.complete(
            o.ReferenceResult(
                producer=show,
                fields=tuple(
                    (k, r.publish(_data("view", value))) for k, value in display.items()
                ),
            )
        )
    return dict(
        parity,
        report=report.digest,
        execution=execution.digest,
        checker=checker_digest,
        panel=FIT_PANEL,
        diagnostic=diagnostic.digest,
        verification=verdict.digest,
    )


def _require(test: bool) -> None:
    if not test:
        raise o.PublicationError("restart replay differs from its authorized evidence")


def replay(
    root: Path, receipt: dict[str, Any], *, export: bool = False
) -> dict[str, Any]:
    """Recover all exact values and check the pinned producer, membership and views."""
    with catalog(root).transaction() as r:
        _require(receipt["panel"] == FIT_PANEL and receipt["archive"] == ARCHIVE)
        report = r.read(o.ArtifactRef(digest=receipt["report"]), o.ReferenceResult)
        presentation = r.read(report.producer, o.Application)
        diagnostic = o.ArtifactRef(digest=receipt["diagnostic"])
        _require(
            presentation.arguments == (("diagnostic", diagnostic),)
            and r.read(presentation.definition, o.Definition).implementation
            == PRESENTATION
        )
        saved = r.read(diagnostic, o.ReferenceResult)
        selection = r.read(saved.producer, o.Application)
        _require(
            r.read(selection.definition, o.Definition).implementation == DIAGNOSTIC
        )
        (name, proof), *cited = selection.arguments
        gaps = tuple(cited)
        _require(
            name == "verification"
            and proof == o.ArtifactRef(digest=receipt["verification"])
        )
        verdict = r.read(proof, o.VerificationResult)
        _require(verdict.fields == o.Verdict(decision="passed", reason=GUARANTEE))
        verifier = r.read(verdict.producer, o.Application)
        _require(
            r.read(verifier.definition, o.Definition).implementation
            == receipt["checker"]
        )
        (_, owner), (_, scope), (_, source) = verifier.arguments
        roots = {
            "execution",
            "verification",
            "report",
            "checker",
            "panel",
            "diagnostic",
        }
        parity = {k: v for k, v in receipt.items() if k not in roots}
        _require(
            r.read(scope, o.Data)
            == _data("scope", [FIT_PANEL, GUARANTEE, ARCHIVE, parity])
        )
        _require(proof in r.checks(owner))
        _require(owner == o.ArtifactRef(digest=receipt["execution"]))
        data = r.read(source, o.Data)
        scores: Scores = tuple(
            (tuple(k), tuple(map(Fraction, row))) for k, row in json.loads(data.content)
        )
        _require(_exact(scores) == data and len(scores) == len(gaps) == 1978)
        entries: list[Entry] = []
        for i, ((key, row), (label, citation)) in enumerate(
            zip(scores, gaps, strict=True)
        ):
            call = r.read(owner.select(i), o.Application)
            _require(call.definition == o.reference(METRIC))
            (_, fit), (_, entry) = call.arguments
            _require(json.loads(r.read(fit, o.Data).content)[0] == FIT_PANEL)
            selected, groups = json.loads(r.read(entry, o.Data).content)
            _require(selected == list(key))
            entries.append((key, tuple(tuple(g) for g in groups)))
            _require(
                label == "/".join(map(str, key)) and citation.selector == (FIELDS[-1],)
            )
            metric = r.read(
                o.ArtifactRef(digest=citation.digest),
                o.MetricResult,
                producer=owner.select(i),
            )
            _require(metric.fields == _words(row))
            # Check the actual selector through VIPER, including the owner
            # and its original producing call, before rendering this view.
            _require(r.resolve(citation) == metric.fields[-1][1])
        products = projections(scores, tuple(entries))
        summaries = summarize(scores)
        for group, (label, ref) in zip(summaries, saved.fields, strict=True):
            _require(
                label == group[0]
                and r.read(ref, o.Data) == _data("summary", [_group(group), group[1]])
            )
        display = views(scores, summaries, gaps)
        for (k, value), (label, ref) in zip(
            display.items(), report.fields, strict=True
        ):
            _require(k == label and r.read(ref, o.Data) == _data("view", value))
    if export:
        for filename, raw in products.items():
            (root / filename).write_bytes(raw)
    return {
        "receipt": receipt,
        "views": display,
        "groups": [(g[0], g[1]) for g in summaries],
        "measurements": [
            {
                "key": key,
                "fields": dict(zip(FIELDS, map(str, row), strict=True)),
                "binary64": dict(_words(row)),
                "citation": citation.model_dump(),
            }
            for (key, row), (_, citation) in zip(scores, gaps, strict=True)
        ],
    }
