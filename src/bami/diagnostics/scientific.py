"""Ask two questions of the same authorized restart comparisons."""

from collections.abc import Mapping

from viper import portable
from viper.ontology import ArtifactRef, MetricResult

from bami.diagnostics.portable_selection import Key, Panel

type Measurements = Mapping[Key, ArtifactRef[MetricResult]]
type Question = tuple[portable.Diagnostic, tuple[portable.Observation, ...]]

PAIR = portable.Diagnostic(
    question="How often do the programs exchange identities across restarts?",
    field="same_minus_swapped",
    group_by="program pair",
    inclusion="Include every authorized common-restart comparison once.",
    interpretation="A negative gap favors the swapped assignment. Ties stay eligible.",
)
HOLDOUT = portable.Diagnostic(
    question="How sensitive is the overall reversal rate to each restart?",
    field=PAIR.field,
    group_by="omitted restart",
    inclusion="Exclude a comparison if either restart is the omitted one.",
    interpretation=PAIR.interpretation,
)


def questions(panel: Panel, records: Measurements) -> tuple[Question, Question]:
    """Use the independently recovered panel order and the producing run's ID map."""
    keys = tuple(key for key, _ in panel.entries)
    if len(keys) != len(records) or set(keys) != records.keys():
        raise ValueError("expected the complete authorized comparison inventory")
    if any(
        not isinstance(ref, ArtifactRef) or ref.selector for ref in records.values()
    ):
        raise ValueError("expected a whole metric result for each comparison")
    if len(set(records.values())) != len(keys):
        raise ValueError("each comparison requires its own measurement")
    pairs: list[portable.Observation] = []
    holdouts: list[portable.Observation] = []
    for key in keys:
        a, b, r, s = key
        if not 1 <= r < s <= 12:
            raise ValueError("expected ordered, one-based restart indices")
        subject = f"{a}/{b}@{r}/{s}"
        pairs.append(
            portable.Observation(
                subject=subject, group=f"{a}/{b}", metric_id=records[key]
            )
        )
        for omit in range(1, 13):
            holdouts.append(
                portable.Observation(
                    subject=subject,
                    group=str(omit),
                    metric_id=records[key],
                    exclusion=f"uses restart {omit}" if omit in (r, s) else None,
                )
            )
    return (PAIR, tuple(pairs)), (HOLDOUT, tuple(holdouts))


def save_findings(
    panel: Panel, records: Measurements
) -> tuple[ArtifactRef, ArtifactRef]:
    """Keep the two result IDs independently addressable."""
    (_, pairs), (_, holdouts) = questions(panel, records)
    return PAIR.save(pairs), HOLDOUT.save(holdouts)


def audit_findings(
    panel: Panel, records: Measurements, ids: tuple[ArtifactRef, ArtifactRef]
) -> None:
    """Recheck the authoritative keys and policies in addition to VIPER's replay."""
    for ref, (definition, rows) in zip(ids, questions(panel, records), strict=True):
        result = portable.audit(ref)
        if (
            not isinstance(result, portable.DiagnosticResult)
            or result.diagnostic != definition
        ):
            raise ValueError("different scientific question")
        expected: dict[str, list[portable.Observation]] = {}
        for row in rows:
            expected.setdefault(row.group, []).append(row)
        actual = [
            (f.selection.group, [m.observation for m in f.selection.members])
            for f in result.findings
        ]
        if actual != list(expected.items()):
            raise ValueError("different comparison, group, exclusion or measurement")
