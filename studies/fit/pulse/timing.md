# Did monthly GDP improve the timing comparison?

**With one or two months of GDP available, the rule beat the quarterly transition model on the same dates. Both advantages disappeared when we removed one holding period around March 2020.** All three versions trailed Canadian equities. This exploratory follow-up leaves the [original return test](returns.md) unchanged.

After seeing the original loss and the [monthly GDP probability scores](conditional.md), we fixed three quarterly schedules. At each stage's release cutoff, choose XIU if expansion plus recovery exceeds 50%, otherwise XSB. Use that stage again next quarter. Delay every trade to the third common close strictly after the cutoff. The comparator acts at the same close using the last quarterly transition estimates reconstructed from published GDP. Use the original corrected CAD total returns and 10 basis points per side, including entry and exit.

Each row uses 39 completed target records from 2017 Q1 through 2026 Q3. The last sets only the exit. The separate live update lacks counterparts at all stages. The 38 intervals within each row are consecutive. Rows overlap with each other and have different trading dates. They cannot establish which schedule is better.

## Compound annual returns and maximum daily drawdowns

Each cell shows return followed by drawdown. The mix rebalances to the rule's average target equity weight, known only in retrospect.

| Months and execution span | Monthly rule | Transition | Mix | XIU | XSB | 50/50 | Last observed state |
|---|---|---|---|---|---|---|---|
| 0 · 2017-03-07 to 2026-09-02 | 8.42% / −35.45% | 10.16% / −35.45% | 9.38% / −26.35% | 12.40% / −35.45% | 2.00% / −8.65% | 7.19% / −20.18% | 9.44% / −16.37% |
| 1 · 2017-04-05 to 2026-10-02 | 10.27% / −16.04% | 9.36% / −35.45% | 8.87% / −24.43% | 12.23% / −35.45% | 1.95% / −8.65% | 7.26% / −20.00% | 7.43% / −16.37% |
| 2 · 2017-05-03 to 2026-11-04 | 11.50% / −16.37% | 10.87% / −35.45% | 9.92% / −26.82% | 12.68% / −35.45% | 1.97% / −8.65% | 7.39% / −19.82% | 9.87% / −16.37% |

Equity decisions numbered 27, 25 and 28 of 38. The rules switched 8, 18 and 14 times, with gross turnover of 17.98, 37.96 and 29.97 times wealth. Delaying execution to the tenth close changed their annual differences versus transitions to −2.68, −0.50 and +1.37 percentage points. At the third close, the direction of each difference held at 0, 5 and 25 basis points per side.

## How much did the selloff matter?

The one-month rule held bonds from December 30, 2019 to April 3, 2020 while XIU lost 21.32%. The two-month rule held bonds from February 5 to May 5 while XIU lost 14.04%. Both missed rallies elsewhere. For example, the one-month rule earned 1.70% in bonds while equities rose 14.57% from December 28, 2018 to April 3, 2019.

A **post hoc** check set both asset returns to zero in the entire interval containing March 23, 2020, retaining decisions and charging for trades. Omitting only 2020 entries misses the December 2019 position. Terminal CAD per initial dollar for the one-month rule was 2.51 versus 2.97 for transitions and 2.60 for its mix. At two months it was 2.75 versus 3.10 and 2.72. The dates show why the result is fragile. They do not show that either signal anticipated the pandemic. A fresh prospective sample is needed.

Use the private [conditional report](conditional.md), [quarterly replay](regime.md) and [ETF inputs](returns.md) from the same snapshot.

```sh
python3 -B -m unittest studies.fit.pulse.test_timing
python3 -B -m studies.fit.pulse.timing "$dest/conditional/report.json" "$dest/regime/regime.json" "$dest/returns"
```
