# CNMF-03d: direct detection likelihood

## Hypothesis

The count-rate model estimates the expected count using magnitudes. The
probability of observing a gene may be better estimated directly from detection
indicators, separating absence patterns from expression magnitude.

## Inputs and provenance

Reuse the authenticated CNMF-03c training and development partitions,
coefficient archive, reference signatures, NMF seeds and scoring implementation.

## Methods

Let $A_{ig}=1[C_{ig}>0]$, $x_i=L_i/\bar L$, and $p_{ig}=1-e^{-x_it_g}$.
For each gene, minimize the negative Bernoulli log-likelihood with half a
detected and half an undetected pseudo-cell at mean library depth:

$$
F_g(t)=\sum_{i:A_{ig}=0} x_it
-\sum_{i:A_{ig}=1}\log(1-e^{-x_it})
+\frac12t-\frac12\log(1-e^{-t}).
$$

The derivative is strictly increasing on $t>0$ because each detected term
has second derivative $x_i^2 e^{x_it}/(e^{x_it}-1)^2>0$.
The pseudo-observations guarantee a finite positive unique minimum.
Bracket and bisect the derivative roots in binary64 using 48 steps.
Freeze the resulting rates for development. Construct bounded Pearson
detection residuals exactly as in CNMF-03c. Compare equal-weight signed
channels and doubled negative channels, with both weighted and deweighted
biological projections for the latter. Keep all other settings fixed.

## Decision

Use both independent Dixit grades and report common-target RMSE,
retention, consistency, separation and coordinate-mass percentages.
This is an exploratory follow-up, with confirmation data sealed.
