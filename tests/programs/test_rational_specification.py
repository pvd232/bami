"""Check exact scalar compilation, including the full domain of definition."""

from fractions import Fraction

import pytest
from viper import metrics, publication
from viper.metrics import metric

from bami.diagnostics.population_rate import population_rate
from bami.proofs import PopulationRate


@metric(specification=PopulationRate.rate)
def scaled(kept, total):
    return (kept + kept) / (total + total)


@metric(specification=PopulationRate.rate)
def wrong_denominator(kept, total):
    return kept / (total + 1)


@metric(specification=PopulationRate.rate)
def smaller_domain(kept, total):
    # Cancelling the extra factor would hide a zero divisor at kept = 0.
    return (kept * kept) / (total * kept)


@metric(specification=PopulationRate.rate)
def float_intermediate(kept, total):
    # Python performs the literal division in binary64 before seeing a Fraction.
    return (1 / 3) * (3 * kept) / total


@metric(specification=PopulationRate.rate)
def unsupported(kept, total):
    return abs(kept) / total


@pytest.fixture(autouse=True)
def workspace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "viper.toml").write_text("[workspace]\nschema_version = 2\n")


@pytest.mark.parametrize("fn", [population_rate, scaled])
def test_exact_ratio_and_undefined_population(fn, published):
    plan = metrics.compile(fn)
    assert plan.eligible
    assert plan.evaluate(1, 0) is None
    with pytest.raises(metrics.MetricError, match="undefined"):
        metrics.evaluate(plan, 0, 0)
    assert plan.evaluate(0, 3).exact("value") == 0
    result = metrics.load(metrics.evaluate(plan, Fraction(2, 5), Fraction(3, 5)))
    assert result.status == "certified"
    assert result.exact("value") == Fraction(2, 3)
    assert result.value == float(Fraction(2, 3))
    with pytest.raises(ValueError, match="verified stage measurement"):
        publication.document(computation=fn, result=result)
    recorded = published["population_rate"]
    content = publication.document(computation=population_rate, result=recorded)
    assert b"viperMatch" in content
    assert publication.verify(content, computation=population_rate, result=recorded)
    with pytest.raises(ValueError, match="document differs"):
        publication.verify(
            content.replace(b"2/3", b"1/3"),
            computation=population_rate,
            result=recorded,
        )
    with pytest.raises(TypeError, match="exact integers or Fractions"):
        plan.evaluate(2.0, 3)


@pytest.mark.parametrize("fn", [wrong_denominator, smaller_domain])
def test_lean_rejects_incorrect_value_or_domain(fn):
    # Both inputs are nonzero, so sampling this call alone misses the domain bug.
    with pytest.raises(ValueError, match="Lean.*prov"):
        metrics.compile(fn, 2, 3)


@pytest.mark.parametrize("fn", [unsupported, float_intermediate])
def test_inexact_or_unsupported_syntax_has_no_native_fallback(fn, monkeypatch):
    def native(*args, **kwargs):
        pytest.fail("a Lean-bound metric entered native execution")

    monkeypatch.setattr(metrics, "execute_bound", native)
    reason = "unsupported|literal|integer|float|binary64"
    with pytest.raises(ValueError, match=reason):
        metrics.compile(fn)
    with pytest.raises(ValueError, match=reason):
        metrics.evaluate(fn, 2, 3)
