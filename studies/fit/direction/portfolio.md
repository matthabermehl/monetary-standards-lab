# Did the four Canadian signals work together?

**The surprise rule earned 47.30% after costs, behind 54.22% for buying equal amounts of equities and short bonds and holding them.** The change rule earned 57.92% but held more equities. A passive mix with the same average equity exposure earned 60.09%. All three rules trailed their own exposure controls at both trading delays after costs.

## One account from March 13, 2023 through November 27, 2026

These are cumulative CAD total returns across 933 daily intervals, with 10 basis points charged on each purchase and sale. Average XIU measures the share of the account invested in Canadian equities at the start of each interval. XSB holds the remainder in short bonds.

| Allocation | First close | Third close | Average XIU, first / third |
|---|---:|---:|---:|
| Surprise | 47.30% | 44.79% | 49.34% / 49.31% |
| Passive matched to surprise | 48.65% | 48.63% | 49.34% / 49.31% |
| Change | 57.92% | 56.99% | 63.15% / 63.24% |
| Passive matched to change | 60.09% | 60.16% | 63.15% / 63.24% |
| Level | 36.01% | 35.29% | 34.59% / 34.69% |
| Passive matched to level | 37.29% | 37.36% | 34.59% / 34.69% |
| Initially half in each | 54.22% | 54.22% | 56.19% / 56.19% |
| XIU only | 94.65% | 94.65% | 100% / 100% |
| XSB only | 13.79% | 13.79% | 0% / 0% |

The matched controls use hindsight. For each rule and delay, solve for the initial equity share that drifts to the same time-average exposure under buy-and-hold. For example, the first-close surprise control started at 43.10% equity. Its largest daily closing drawdown was 5.70%, compared with 12.86% for the rule. Equal average exposure does not imply equal risk.

Trading mattered. Without fees, surprises earned 51.57% versus 48.94% matched at the first delay and 48.99% versus 48.92% at the third. At the first delay and 10 bp, purchases plus sales totalled $35.27 per initial dollar, including initial purchase and liquidation. At 25 bp the surprise returns fell to 41.11% and 38.70%, versus 48.20% and 48.18% matched.

## What each quarter of the account did

| Source | Surprise | Change | Level |
|---|---|---|---|
| [Policy](policy.md) | Target less prior survey median | Target less prior target | Target less 2% |
| [COA](priced.md) | Realized compounded CORRA less prior futures implication | Realized less preceding realization | Realized less 2% |
| [Monthly GDP](growth.md) | First growth less numeric advance | First growth | First growth |
| [Quarterly GDP](growth.md) | First growth less two-month bridge | First growth | First growth |

Negative rate gaps and positive GDP readings select XIU. Opposite signs select XSB. Exact ties split equally. Each signal persists until the next eligible release in that family. The parent reports supply settled events and reference values. Their forward returns and trade costs never enter the decisions. The first eligible trade falls at the first or third common close strictly after release. Both accounts start together once all four signals are available at the longer delay. November 30 was the earliest late GDP release missing from the settled lists. Both accounts liquidate on the preceding close.

At inception, policy was neutral, monthly GDP selected XIU, quarterly GDP selected XSB and COA selected XSB under the surprise rule. This gave XIU 37.5%. The monthly vote dated to November 29, 2022 because intervening releases lacked eligible estimates. The replay used 30 policy, 35 monthly GDP, 15 quarterly GDP and 45 COA observations including those opening votes. They produced 110 allocation dates including inception. On each date the account pools all four equal votes and rebalances once, including any drift. Simultaneous opposing orders cancel. Between dates holdings drift. Purchases and sales pay fees on actual value traded, funded within the account. The last close converts holdings to cash once.

This short period includes a large equity gain. Overlapping information and repeated positions limit independent evidence. Earlier event results were known when the portfolio rules were recorded privately. Publication dates are reconstructed. Only one survey page has a modification date before its meeting. Historical COA marks often had zero volume and first copies of the rate index were unavailable. GDP estimates are incomplete proxies for expectations. The [return reconstruction](../pulse/returns.md) assumes fractional units and ex-date reinvestment. Exact closing fills, taxes and payment delays remain untested. This exercise has no fresh holdout.

## Replay

Use the three private parent reports and their shared market snapshot. The output records hashes, release dates, pooled weights, fee scenarios, turnover and drawdowns.

```sh
mkdir -p "$dest/portfolio"
python -m studies.fit.direction.portfolio "$dest" "$GDP_PULSE/returns" > "$dest/portfolio/report.json"
python -m unittest studies.fit.direction.test_portfolio
```
