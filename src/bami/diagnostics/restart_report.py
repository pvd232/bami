"""Bind a restart experiment to two worker starts, its ordered results and views."""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path
from typing import Any

from viper import compiler, diagnostics
from viper import ontology as o

from .restart_panel import (
    Entry,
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
from .scientific import FIELD, HOLDOUT, PAIR

type Bindings = tuple[tuple[str, o.ArtifactRef[Any, Any]], ...]
GUARANTEE = "Exact restart comparison against independent Lean evaluation and the pinned packed archive"
VIEWS = ("overview", "program pairs", "omitted restarts", "reversals")
# The full panel fingerprint includes the numerical rows. A standalone report
# only stores their provenance, so pin that independently for replay.
FIT_IDENTITY = "3d7ff4713b23fc8c125886535e14f8226dad7dc98666f4a2c3f893972b64b0aa"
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
            FIELD,
            "negative-is-reversal",
            dict(PAIR),
            dict(HOLDOUT),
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


def _data(kind: str, value: Any) -> o.Data:
    return o.Data(format=f"bami/{kind}/1", content=canonical(value))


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
    return o.Data(
        format="viper/metric-batch/1",
        content=canonical([(key, list(map(str, row))) for key, row in scores]),
    )


STATISTICS = ("eligible", "reversals", "ties", "rate", "mean", "variance")


def _statistics(group):
    saved = _group(group)
    return tuple((key, bits(Fraction(saved[key]))) for key in STATISTICS)


def _summary_values(group: Summary) -> tuple[tuple[str, Fraction], ...]:
    values = _group(group)
    return tuple((name, Fraction(values[name])) for name in STATISTICS)


def _membership(group: Summary, count: int) -> o.Data:
    """Keep original eligible positions and explain every omitted restart."""
    name, positions = group[:2]
    excluded = []
    policy = dict(PAIR)
    if name.startswith("omit "):
        omit = int(name.split()[1])
        policy = dict(HOLDOUT)
        allowed = set(positions)
        excluded = [
            (i, f"uses restart {omit}") for i in range(count) if i not in allowed
        ]
    return o.Data(
        format="viper/metric-membership/1",
        content=canonical(
            [FIELD, name.removeprefix("omit "), policy, positions, excluded]
        ),
    )


def _subjects(scores: Scores) -> o.Data:
    return o.Data(
        format="viper/metric-subjects/1",
        content=canonical([f"{a}/{b}@{r}/{s}" for (a, b, r, s), _ in scores]),
    )


def _summaries(batch, groups, scores):
    """Retain each statistic from the independently checked packed archive."""
    subjects = _subjects(scores)

    def verify(rows):
        # The packed comparison checked each group before publication.
        if any(
            row != _summary_values(group)
            for row, group in zip(rows, groups, strict=True)
        ):
            raise ValueError("summary differs from the packed comparison")
        return _data("summary-scope", [ARCHIVE, batch.verification.digest, DIAGNOSTIC])

    refs = batch.summaries(
        metric=o.Definition(
            purpose="metric",
            implementation=DIAGNOSTIC,
            inputs=("verification", "subjects", "membership"),
            outputs=STATISTICS,
        ),
        arguments=(
            {"subjects": subjects, "membership": _membership(group, len(scores))}
            for group in groups
        ),
        values=map(_summary_values, groups),
        checker=ARCHIVE,
        verify=verify,
        reason=SUMMARY_GUARANTEE,
    )
    return tuple((group[0], ref) for group, ref in zip(groups, refs, strict=True))


SUMMARY_GUARANTEE = (
    "Exact group statistics and eligible masks checked against the packed archive"
)


def _check_summaries(records, results, groups, proof, scores):
    first = records.read(results[0][1], o.MetricResult)
    owner = o.ArtifactRef(digest=first.producer.digest)
    expected_scope = o.reference(
        _data("summary-scope", [ARCHIVE, proof.digest, DIAGNOSTIC])
    )
    for check_ref in records.checks(owner):
        verdict = records.read(check_ref, o.VerificationResult)
        call = records.read(verdict.producer, o.Application)
        if (
            verdict.fields == o.Verdict(decision="passed", reason=SUMMARY_GUARANTEE)
            and call.arguments[:2] == (("subject", owner), ("scope", expected_scope))
            and records.read(call.definition, o.Definition).implementation == ARCHIVE
        ):
            break
    else:
        raise o.PublicationError("missing independent summary check")
    fields = compiler.exact_batch(records, owner, check_ref)
    subjects = _subjects(scores)
    for i, ((name, ref), group, exact) in enumerate(
        zip(results, groups, fields, strict=True)
    ):
        result = records.read(ref, o.MetricResult, producer=owner.select(i))
        request = records.read(result.producer, o.Application)
        _require(
            name == group[0]
            and exact == _summary_values(group)
            and records.read(request.definition, o.Definition).implementation
            == DIAGNOSTIC
            and request.arguments[0] == ("verification", proof)
            and request.arguments[1][0] == "subjects"
            and records.read(request.arguments[1][1], o.Data) == subjects
            and request.arguments[2][0] == "membership"
            and records.read(request.arguments[2][1], o.Data)
            == _membership(group, len(scores))
        )


def run(inputs: Path, archive: Path, root: Path, checker: Path) -> dict[str, Any]:
    """Issue before dispatch and publish all dependent results in one transaction."""
    panel = recover_panel(inputs)
    if panel.fingerprint() != FIT_PANEL or not lean_decision(inputs, panel):
        raise ValueError("unauthorized restart selection")
    fit = _data("fit", [FIT_PANEL, json.loads(panel.identity)])
    execution = diagnostics.issue_batch(
        root,
        metric=METRIC,
        arguments=(
            {"fit": fit, "comparison": _data("comparison", entry)}
            for entry in panel.entries
        ),
        workers=2,
    )
    checker_digest = digest(checker.read_bytes())
    scores = evaluate(inputs, panel, checker, execution.digest)
    groups = summarize(scores)
    parity = compare(scores, groups, archive, inputs)

    def verify(rows):
        # Check the exact publication payload against both frozen numerical streams.
        published = tuple(
            (key, tuple(q for _, q in row))
            for (key, _), row in zip(panel.entries, rows, strict=True)
        )
        projections(published, panel.entries)
        if published != scores or digest(checker.read_bytes()) != checker_digest:
            raise ValueError("checker or measured rows changed")
        return _data("scope", [FIT_PANEL, GUARANTEE, ARCHIVE, parity])

    with diagnostics.publish_batch(
        root,
        execution,
        values=(tuple(zip(FIELDS, row, strict=True)) for _, row in scores),
        checker=checker_digest,
        verify=verify,
        reason=GUARANTEE,
    ) as batch:
        gaps = tuple(
            ("/".join(map(str, k)), ref.select(FIELDS[-1]))
            for (k, _), ref in zip(scores, batch.measurements, strict=True)
        )
        results = _summaries(batch, groups, scores)
        diagnostic = batch.diagnostic(
            implementation=DIAGNOSTIC, sources=gaps, fields=results
        )
        by_pair = batch.diagnostic(
            implementation=digest(canonical(dict(PAIR))), fields=results[1:-12]
        )
        omissions = batch.diagnostic(
            implementation=digest(canonical(dict(HOLDOUT))), fields=results[-12:]
        )
        display = views(scores, groups, gaps)
        report = batch.report(
            implementation=PRESENTATION,
            diagnostics={
                "diagnostic": diagnostic,
                "program_pairs": by_pair,
                "omitted_restarts": omissions,
            },
            views={k: _data("view", value) for k, value in display.items()},
        )
    return dict(
        parity,
        report=report.digest,
        execution=execution.digest,
        checker=checker_digest,
        panel=FIT_PANEL,
        diagnostic=diagnostic.digest,
        verification=batch.verification.digest,
    )


def _require(test: bool) -> None:
    if not test:
        raise o.PublicationError("restart replay differs from its authorized evidence")


def replay(
    root: Path, receipt: dict[str, Any], *, export: bool = False
) -> dict[str, Any]:
    """Recover all exact values and check the pinned producer, membership and views."""
    with diagnostics.read_batch(root) as r:
        _require(receipt["panel"] == FIT_PANEL and receipt["archive"] == ARCHIVE)
        report = r.read(o.ArtifactRef(digest=receipt["report"]), o.ReferenceResult)
        presentation = r.read(report.producer, o.Application)
        diagnostic = o.ArtifactRef(digest=receipt["diagnostic"])
        _require(
            presentation.arguments[:1] == (("diagnostic", diagnostic),)
            and r.read(presentation.definition, o.Definition).implementation
            == PRESENTATION
        )
        saved = r.read(diagnostic, o.ReferenceResult)
        selection = r.read(saved.producer, o.Application)
        if r.read(selection.definition, o.Definition).implementation != DIAGNOSTIC:
            raise o.PublicationError(
                "incompatible diagnostic definition, use the original report reader"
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
        is_batch = data.format == "viper/metric-batch/2"
        if is_batch:
            values = compiler.exact_batch(r, owner, proof)
            keys = []
            for i, fields in enumerate(values):
                _require(tuple(k for k, _ in fields) == FIELDS)
                call = r.read(owner.select(i), o.Application)
                entry = r.read(call.arguments[1][1], o.Data)
                keys.append(tuple(json.loads(entry.content)[0]))
            scores: Scores = tuple(
                (key, tuple(q for _, q in fields))
                for key, fields in zip(keys, values, strict=True)
            )
        else:
            scores = tuple(
                (tuple(k), tuple(map(Fraction, row)))
                for k, row in json.loads(data.content)
            )
            _require(
                data
                in (
                    _exact(scores),
                    _data("exact", [(key, list(map(str, row))) for key, row in scores]),
                )
            )
        _require(len(scores) == len(gaps) == 1978)
        entries: list[Entry] = []
        saved_fit = None
        for i, ((key, row), (label, citation)) in enumerate(
            zip(scores, gaps, strict=True)
        ):
            call = r.read(owner.select(i), o.Application)
            _require(call.definition == o.reference(METRIC))
            (_, fit), (_, entry) = call.arguments
            if saved_fit is None:
                record = r.read(fit, o.Data)
                fingerprint, identity = json.loads(record.content)
                _require(
                    fingerprint == FIT_PANEL
                    and digest(canonical(identity)) == FIT_IDENTITY
                    and record == _data("fit", [FIT_PANEL, identity])
                )
                saved_fit = fit
            _require(fit == saved_fit)
            record = r.read(entry, o.Data)
            selected, groups = json.loads(record.content)
            _require(record.format == "bami/comparison/1" and selected == list(key))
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
        products = projections(scores, tuple(entries))
        summaries = summarize(scores)
        current = is_batch or data.format == "viper/metric-batch/1"
        _require(len(presentation.arguments) == (3 if current else 1))
        if is_batch:
            _check_summaries(r, saved.fields, summaries, proof, scores)
        else:
            for group, (label, ref) in zip(summaries, saved.fields, strict=True):
                _require(label == group[0])
                if current:
                    result = r.read(ref, o.MetricResult)
                    request = r.read(result.producer, o.Application)
                    _require(
                        result.fields == _statistics(group)
                        and r.read(request.definition, o.Definition).implementation
                        == DIAGNOSTIC
                        and request.arguments[0] == ("verification", proof)
                        and request.arguments[1][0] == "membership"
                    )
                    ref = request.arguments[1][1]
                _require(
                    r.read(ref, o.Data) == _data("summary", [_group(group), group[1]])
                )
        if current:
            for (name, question), expected, policy, fields in zip(
                presentation.arguments[1:],
                ("program_pairs", "omitted_restarts"),
                (PAIR, HOLDOUT),
                (saved.fields[1:-12], saved.fields[-12:]),
                strict=True,
            ):
                finding = r.read(question, o.ReferenceResult)
                request = r.read(finding.producer, o.Application)
                _require(
                    name == expected
                    and finding.fields == fields
                    and request.arguments == (("verification", proof), *fields)
                    and r.read(request.definition, o.Definition).implementation
                    == digest(canonical(dict(policy)))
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
