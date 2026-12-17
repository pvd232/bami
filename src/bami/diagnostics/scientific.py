"""Ask two questions of the same authorized restart comparisons."""

from collections.abc import Mapping
from types import MappingProxyType

from viper import portable
from viper.ontology import ArtifactRef, ReferenceResult

from bami.diagnostics.portable_selection import Key, Panel

type Measurements = Mapping[Key, ArtifactRef[portable.MetricResult]]
type Question = tuple[Mapping[str, str], tuple[portable.Observation, ...]]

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
) -> tuple[ArtifactRef[ReferenceResult], ArtifactRef[ReferenceResult]]:
    """Keep the two result IDs independently addressable."""
    (_, pairs), (_, holdouts) = questions(panel, records)
    return (
        portable.diagnose(pairs, field=FIELD, metadata=PAIR),
        portable.diagnose(holdouts, field=FIELD, metadata=HOLDOUT),
    )


def audit_findings(
    panel: Panel,
    records: Measurements,
    ids: tuple[ArtifactRef[ReferenceResult], ArtifactRef[ReferenceResult]],
) -> None:
    """Recheck the authoritative keys and policies in addition to VIPER's replay."""
    for ref, (expected_metadata, rows) in zip(
        ids, questions(panel, records), strict=True
    ):
        field, metadata, groups = portable.selections(ref, verify=True)
        if field != FIELD or metadata != expected_metadata:
            raise ValueError("different scientific question")
        expected: dict[str, list[portable.Observation]] = {}
        for row in rows:
            expected.setdefault(row.group, []).append(row)
        if groups != tuple(tuple(group) for group in expected.values()):
            raise ValueError("different comparison, group, exclusion or measurement")
