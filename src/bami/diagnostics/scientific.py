"""Ask two questions of the same authorized restart comparisons."""

from collections.abc import Mapping
from types import MappingProxyType

from viper import diagnostics
from viper.ontology import ArtifactRef, MetricResult, ReferenceResult

from bami.diagnostics.restart_panel import Key, Panel

type Measurements = Mapping[Key, ArtifactRef[MetricResult]]
type Binding = (
    tuple[str, ArtifactRef[MetricResult]] | tuple[str, ArtifactRef[MetricResult], str]
)
type Question = tuple[Mapping[str, str], dict[str, tuple[Binding, ...]]]

FIELD = "same_minus_swapped"
PAIR = MappingProxyType(
    {
        "question": "How often do the programs exchange identities across restarts?",
        "group_by": "program pair",
        "inclusion": "Include every authorized common-restart comparison once.",
        "interpretation": "A negative gap favors the swapped assignment. Ties stay eligible.",
    }
)
HOLDOUT = MappingProxyType(
    {
        "question": "How sensitive is the overall reversal rate to each restart?",
        "group_by": "omitted restart",
        "inclusion": "Exclude a comparison if either restart is the omitted one.",
        "interpretation": PAIR["interpretation"],
    }
)


def questions(panel: Panel, records: Measurements) -> tuple[Question, Question]:
    """Use the independently recovered panel order and the producing run's ID map."""
    keys = tuple(key for key, _ in panel.entries)
    if len(keys) != len(records) or set(keys) != records.keys():
        raise ValueError("expected the complete authorized comparison inventory")
    if any(not isinstance(ref, ArtifactRef) or ref.selector for ref in records.values()):
        raise ValueError("expected a whole metric result for each comparison")
    if len(set(records.values())) != len(keys):
        raise ValueError("each comparison requires its own measurement")
    pairs: dict[str, list[Binding]] = {}
    holdouts: dict[str, list[Binding]] = {str(i): [] for i in range(1, 13)}
    for key in keys:
        a, b, r, s = key
        if not 1 <= r < s <= 12:
            raise ValueError("expected ordered, one-based restart indices")
        subject = f"{a}/{b}@{r}/{s}"
        measurement = records[key]
        included = (subject, measurement)
        pairs.setdefault(f"{a}/{b}", []).append(included)
        for omit in range(1, 13):
            holdouts[str(omit)].append(
                (subject, measurement, f"uses restart {omit}")
                if omit in (r, s)
                else included
            )
    return (
        (PAIR, {name: tuple(group) for name, group in pairs.items()}),
        (HOLDOUT, {name: tuple(group) for name, group in holdouts.items()}),
    )


def save_findings(
    panel: Panel, records: Measurements
) -> tuple[ArtifactRef[ReferenceResult], ArtifactRef[ReferenceResult]]:
    """Keep the two result IDs independently addressable."""
    (_, pairs), (_, holdouts) = questions(panel, records)
    return (
        diagnostics.diagnose(pairs, field=FIELD, metadata=PAIR),
        diagnostics.diagnose(holdouts, field=FIELD, metadata=HOLDOUT),
    )


def audit_findings(
    panel: Panel,
    records: Measurements,
    ids: tuple[ArtifactRef[ReferenceResult], ArtifactRef[ReferenceResult]],
) -> None:
    """Recheck the authoritative keys and policies in addition to VIPER's replay."""
    for ref, (expected_metadata, expected_groups) in zip(
        ids, questions(panel, records), strict=True
    ):
        field, metadata, groups = diagnostics.selections(ref, verify=True)
        if field != FIELD or metadata != expected_metadata:
            raise ValueError("different scientific question")
        if tuple(groups.items()) != tuple(expected_groups.items()):
            raise ValueError("different comparison, group, exclusion or measurement")
