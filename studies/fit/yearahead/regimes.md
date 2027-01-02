# Does an investment warning arrive early enough?

**The warning missed the largest annual fall and stayed on through five subsequent increases.** Its calls exactly matched the sign of the latest published annual change at every scored issue. The evidence supports retaining the continuous measures for comparison and treating the switch as a diagnostic.

## A decision at each quarter-end

Use the [history published by the issue date](accounts.md), with the last complete quarter *q*−1. Calculate two six-month changes, each in percent, as `100 × (level[q−1] / level[q−3] − 1)`. Keep real business structures, machinery and equipment (B) separate from real residential investment (H). A business project slowdown may reduce orders for equipment while residential building continues. At the June 2015 issue, for example, B was down 4.60% and H was up 1.06%. Neither series measures new commitments directly.

The [alert](regimes.py) asks whether consecutive cuts to business investment signal continuing retrenchment. Zero separates shrinking from stable or expanding spending. Requiring a second quarterly decline guards against responding to a single project delay, at the cost of a later call. Two consecutive flat or rising quarters clear the alert. A mixed pair leaves the previous state in force. These thresholds are assumptions chosen for interpretation before scoring this rule. The development period was already familiar.

Reconstruct the state from the most recent qualifying pair in the issue's own vintage. `confirmed_through` gives the last quarter of that pair. For example, the December 2016 issue still had an active alert despite a 0.63% six-month rise. The last confirming pair ended in 2016Q2. A gap before confirmation leaves the state unknown and omits the indicator. Missing endpoints also omit continuous features. A later revision can change the next calculation, never an archived call.

## Direct warning test

At issue *q*, predict whether B will be lower at *q*+4 than at *q*. Score both levels from the first release for *q*+4. Persistence predicts a decline when B at *q*−1 is below B at *q*−5. The quiet comparator never issues a warning. These are standalone direction calls, separate from estimating the effect of a feature on the [joint forecast](design.md).

| Rule | Declines caught | False alarms | Declines missed | Correct quiet calls |
|---|---:|---:|---:|---:|
| Two-quarter alert | 4 | 5 | 4 | 2 |
| Annual sign persistence | 4 | 5 | 4 | 2 |
| Always quiet | 0 | 0 | 8 | 7 |

The 15 annual windows overlap. Count a start only after an observed inactive quarter, comparing consecutive issues as originally made.

* At the first issue, 2015Q1, the warning was off. The following annual fall was 12.31%. We cannot date the start of this run of negative outcomes from this sample. The warning began in 2015Q2. It caught the remaining four negative windows through 2016Q1 and stayed active through 2017Q2. **All nine scored warnings belong to that one episode.**
* After the warning cleared in 2017Q3, the next three declining windows started in 2017Q4, 2018Q1 and 2018Q2. The warning missed all three. It returned in 2019Q1, when the outcome for the 2017Q4 issue was already available. None of the four issues after 2018Q3 has an eligible one-year score.

These data cannot distinguish a reliable new switch from persistence. They offer little support for separate housing, price or policy switches. Retain the magnitudes and check the added indicator separately against the continuous forecast.

## When to check again

Each issue supplies a year of review deadlines in `checks`. They are calendar reminders. Respond to actual publications as they occur and record their dates. For example, after December 31, 2015 the next checks fall on January 31, February 29 and March 31, 2016.

* **Monthly and on announcement** — Check the latest twelve-month all-items CPI, Bank of Canada decisions and any newly funded fiscal commitments. Check factory sales, new orders relative to sales, energy exports and machinery imports as each monthly release arrives. Keep gaps visible. Record the effective date, expected delivery and actual payment separately. A policy announcement alone cannot confirm a change in investment.
* **Quarterly** — On publication, refresh provincial intentions and check the prior two years for preliminary estimates and first actuals. Record the age of the latest plan at each quarter end. Refresh the national accounts, recompute the state and issue a separate forecast. The price watch uses year-over-year growth of complete quarterly average CPI through *q*−1. It flags values outside the 1–3% range around the 2% midpoint in the [2011 agreement](https://www.bankofcanada.ca/2011/11/joint-statement-government-canada-and-bank-of-canada/) and [2016 renewal](https://www.bankofcanada.ca/2016/10/renewal-of-the-inflation-control-target-2016/). This quarterly proxy fell below range only at the 2015Q3 issue. It does not predict the policy decision or change the three features.
* **On benchmark revision and every December 31** — Audit definitions, reference prices and historical revisions. Keep each previous vintage and its original score intact. Evaluate a revised series separately.

The replay tests the quarterly decisions. Monthly reviews and annual audits describe how to monitor the model going forward. No future announcement or calendar date supplies a forecast value.

## Reproduce

From the repository root with the [three archives](accounts.md#reproduction) outside the checkout, run

```sh
python -B -m unittest studies.fit.yearahead.test_regimes
python -B -m studies.fit.yearahead.regimes "$scratch/bank-cache" "$scratch/releases" "$CANADA_CPI"
```

The report lists every issue, including unknown outcomes, and separates starts from the counts on complete cases.
