# Adaptive inflation beliefs

The same [forecast and update functions](beliefs.py) serve every monetary regime. Each model economy has a shared belief. Fiat starts at +2% and the fixed stock at −2%. The common-prior comparison starts both at +2%. Credibility starts at 0.8. The learned value starts at the prior and has zero observations.

Before transactions, use the previous closing balance sheet to calculate pressure `p = loans / (4 × reserves) − 1`. With credibility `c`, prior `a`, learned inflation `m` and inherited scarcity response `s = .22`, forecast the next quarter’s CPI rate in annual equivalent terms.

```text
predicted = clip(c*a + (1-c)*m - .8*s*p, LOW=-.95, HIGH=1.)
```


The numerical bounds keep expected gross inflation positive and limit explosive feedback. The report counts endpoint hits. Convert the forecast to a quarterly rate with `(1 + predicted)**.25 - 1`. It enters wage and price setting, real financing costs, spending and project selection. After all transactions, take the realized quarterly change `r` in the consumer price, which is the quote divided by the household conversion factor. Update once.

```text
y = (1+r)**4 - 1
error_next = y - predicted
learned_next = y                              if experience == 0
learned_next = learned + .35*(y-learned)       otherwise
target = exp(-(abs(y-anchor) + abs(error_next))/.02)
credibility_next = credibility + .10*(target-credibility)
experience_next = experience + 1
anchor_next = anchor
```


The signed error measures surprise relative to the previous prediction. Both persistent disagreement with the prior and recent forecast misses reduce credibility. Accurate observations near the prior rebuild it. With sustained pressure the adjustment still applies even after credibility is lost. Past price changes may already reflect it. This is an assumed feedback rule. None of the gains has been estimated from survey expectations.

The static comparison uses `.2 * lagged_four_quarter_inflation + .8 * (a - s*p)`, including the inherited padding before four observations exist. Adaptive forecasts ignore this padded history. In the static case the update is recorded but has no effect on actions.

## Checks

In an initial synthetic check, a .04 credibility scale left a 1.034 point forecast miss after 80 quarters at −4% against a +2% prior. The .02 scale met the illustrative one-point convergence check. Freezing credibility instead produced a 4.8 point miss. Both checks concern a constant signal at zero pressure. They establish neither empirical credibility nor stability of the wider economy.

| Initial anchor | Repeated annual-equivalent observation | Forecast before quarter 80 | Credibility after quarter 80 |
|---|---|---|---|
| +2% | -4% | -3.737574% | 0.04373031 |
| -2% | +8% | +7.933274% | 0.00665703 |


See the [isolated tests](test_beliefs.py) and [transaction timing checks](test_model.py).
