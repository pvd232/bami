"""Check the shared expression, process boundary and public report reads."""

import json
import os
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
from viper import compiler, diagnostics, metrics, visualization
from viper.ontology import ArtifactRef

from bami.diagnostics import restart_report, scientific
from bami.diagnostics.compiled_restart import restart_metric
from bami.diagnostics.restart_panel import ROLES, canonical
from bami.diagnostics.restart_scores import FIELDS, decode


def test_group_means() -> None:
    """Preserve a second use, a reversed product and changing group cardinality."""
    matrix = np.array([[1], [3], [-2], [5], [4]], dtype="<f4")
    first = ((0, 1), (2,), (3,), (4,))
    second = ((3,), (4,), (0, 1), (2,))
    names, denominator, rows = compiler.evaluate_groups(
        restart_metric,
        matrix,
        axis=("gene",),
        roles=ROLES,
        selections=[first, second, first],
    )
    assert names == FIELDS
    actual = [[Fraction(n, denominator) for n in row] for row in rows]
    assert actual == [
        [10, -8, 8, -10, 1, -1, 2],
        [10, -8, -10, 8, 1, -1, 2],
        [10, -8, 8, -10, 1, -1, 2],
    ]


@pytest.mark.parametrize("bad", [(0, 0), (False,), (3, 1), (-1,), (4,), ()])
def test_group_membership(bad: tuple[int, ...]) -> None:
    """Validate later selections even if the first one already supplied a trace."""
    row = ((0,), (1,), (2,), (3,))
    with pytest.raises(ValueError, match="membership"):
        compiler.evaluate_groups(
            restart_metric,
            np.ones((4, 1), dtype="<f4"),
            axis=("gene",),
            roles=ROLES,
            selections=[row, (*row[:3], bad)],
        )


@pytest.mark.parametrize("value", [True, 1.3, "01", "+1", "1.3"])
def test_worker_integers(value: object) -> None:
    """Reject types and spellings that could silently coerce to an approved value."""
    key = (1, 2, 3, 4)
    for n in [1, "1"]:
        assert decode(canonical([n, [[key, [n] * 7]]])) == ((key, (Fraction(1),) * 7),)
    with pytest.raises(ValueError):
        decode(canonical([1, [[key, [value] * 7]]]))


def test_saved_statistics(monkeypatch: pytest.MonkeyPatch) -> None:
    """Read independently cited aggregates and the original checked result."""
    if "BAMI_REPORT" not in os.environ:
        pytest.skip("set BAMI_REPORT to an existing report directory")
    root = Path(os.environ["BAMI_REPORT"]).resolve()
    receipt = json.loads((root / "receipt.json").read_bytes())
    monkeypatch.chdir(root)

    def unexpected(*args: object, **kwargs: object) -> None:
        pytest.fail("saved reads recomputed the study")

    monkeypatch.setattr(restart_report, "summarize", unexpected)
    monkeypatch.setattr(compiler, "evaluate_groups", unexpected)
    report = ArtifactRef(digest=receipt["report"])
    sources = visualization.sources(report)
    if "program_pairs" not in sources:
        pytest.skip("archived report predates the separate diagnostic records")
    svg = visualization.diagnostic_svg(sources["omitted_restarts"], field="rate")
    assert (
        svg.count("data-ordinal=") == 12 and sources["omitted_restarts"].digest in svg
    )
    by_name = {k: diagnostics.load(v).fields for k, v in sources.items()}
    assert len(by_name["diagnostic"]) == 64
    assert by_name["diagnostic"][1:52] == by_name["program_pairs"]
    assert by_name["diagnostic"][52:] == by_name["omitted_restarts"]
    overall = metrics.load(by_name["diagnostic"][0][1])
    assert overall.status == "certified"
    assert tuple(k for k, _ in overall.fields) == restart_report.STATISTICS
    assert overall.exact("rate") == Fraction(41, 1978)
    assert overall.exact("eligible") == 1978
    assert overall.exact("reversals") == 41
    view = visualization.views(report)
    for role in ["program_pairs", "omitted_restarts"]:
        for (_, ref), row in zip(
            by_name[role], view[role.replace("_", " ")], strict=True
        ):
            summary = metrics.load(ref)
            assert all(
                summary.exact(k) == Fraction(row[k]) for k in restart_report.STATISTICS
            )
    for role, expected in [
        ("program_pairs", scientific.PAIR),
        ("omitted_restarts", scientific.HOLDOUT),
    ]:
        field, policy, groups = diagnostics.selections(sources[role])
        assert (field, policy) == (scientific.FIELD, expected)
        assert diagnostics.selections(sources[role], verify=True) == (
            field,
            policy,
            groups,
        )
        if role == "program_pairs":
            assert len(groups) == 51
            assert sum(map(len, groups.values())) == 1978
        else:
            assert len(groups) == 12
            for omitted, members in groups.items():
                assert len(members) == 1978
                for label, _, *reason in members:
                    restarts = label.split("@")[1].split("/")
                    assert reason == (
                        [f"uses restart {omitted}"] if omitted in restarts else []
                    )
    item = view["reversals"][0]
    ref = ArtifactRef(digest=item["citation"]["digest"])
    assert metrics.load(ref).exact(FIELDS[-1]) == Fraction(item["gap"])
