"""An exact scalar specification for population counts."""

from fractions import Fraction

from viper.metrics import metric

from bami.proofs import PopulationRate


@metric(specification=PopulationRate.rate)
def population_rate(kept: Fraction, total: Fraction) -> Fraction:
    """Compute the retained share for a nonempty population."""
    return kept / total
