"""Require document publication to replay the exact values behind a verdict."""

from collections.abc import Callable
from fractions import Fraction

import numpy as np
import pytest
from viper import diagnostics, metrics, publication
from viper import ontology as o
from viper.evidence import VerificationError

from bami.diagnostics.cell_retention import cell_retention
from bami.diagnostics.population_rate import population_rate


@pytest.mark.parametrize(
    ("metric", "inputs", "expected"),
    [
        pytest.param(
            cell_retention,
            (np.array([True, True, False]), np.array([True, False, False])),
            (("retention", Fraction(2, 3)), ("exclusion", Fraction(1, 3))),
            id="boolean",
        ),
        pytest.param(
            population_rate,
            (2, 3),
            (("value", Fraction(2, 3)),),
            id="rational",
        ),
    ],
)
def test_replay_rejects_false_exact_values(
    metric: Callable[..., object],
    inputs: tuple[object, object],
    expected: tuple[tuple[str, Fraction], ...],
    published,
) -> None:
    """Copy a genuine checker scope and change the values below binary64 precision."""
    genuine = published[metric.__name__]
    with pytest.raises(VerificationError, match="verified stage measurement"):
        publication.verify_result(
            computation=metric, result=metrics.load(metrics.evaluate(metric, *inputs))
        )
    verified = publication.verify_result(computation=metric, result=genuine)
    assert isinstance(verified, o.Result)
    assert verified.ref == genuine.ref
    for field, value in expected:
        assert verified.exact(field) == value
    other = population_rate if metric is cell_retention else cell_retention
    with pytest.raises(VerificationError):
        publication.verify_result(computation=other, result=genuine)
    assert "2/3" in publication.table(computation=metric, result=genuine)

    # Preserve the input references, metric definition and verification metadata.
    owner = o.ArtifactRef(digest=genuine.producer.digest)
    with diagnostics.read_batch() as records:
        call = records.read(genuine.producer, o.Application)
        definition = records.read(call.definition, o.Definition)
        (check,) = records.checks(owner)
        verdict = records.read(check, o.VerificationResult)
        audit = records.read(verdict.producer, o.Application)
        checker = records.read(audit.definition, o.Definition).implementation
        scope = records.read(dict(audit.arguments)["scope"], o.Data)

    # The two Boolean rates still sum to one. Both cases round to the real bits.
    delta = Fraction(1, 2**80)
    wrong = tuple(
        (name, value + (delta if i == 0 else -delta))
        for i, (name, value) in enumerate(expected)
    )
    # Replace only the caller's cached exact values, leaving stored data intact.
    spoofed = genuine.model_copy(update={"_exact": wrong})
    assert spoofed.status == "unverified"
    with pytest.raises(ValueError, match="verified numerical evidence"):
        spoofed.exact(expected[0][0])
    with pytest.raises(VerificationError, match="original metric result reference"):
        publication.verify_result(computation=metric, result=spoofed)
    recovered = publication.verify_result(
        computation=metric, result=metrics.load(genuine.ref)
    )
    assert recovered.ref == genuine.ref
    for field, value in expected:
        assert recovered.exact(field) == value

    request = diagnostics.issue_batch(
        metric=definition, arguments=(dict(call.arguments),), workers=1
    )
    with diagnostics.publish_batch(
        request,
        values=(wrong,),
        checker=checker,
        verify=lambda rows: scope,
        reason=verdict.fields.reason,
    ) as batch:
        (ref,) = batch.measurements
    forged = metrics.load(ref)
    assert forged.status == "certified"
    assert forged.fields == genuine.fields
    assert forged.exact(expected[0][0]) != genuine.exact(expected[0][0])
    with pytest.raises(VerificationError):
        publication.verify_result(computation=metric, result=forged)
    with pytest.raises(VerificationError):
        publication.table(computation=metric, result=forged)
