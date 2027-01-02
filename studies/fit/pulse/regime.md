# How often did the next release change the picture?

**Neither transition model beat its strongest simple comparison.** Use these frequencies to see what happened after similar releases. The Canadian GDP labels describe growth in one quarter. They cannot establish a recession, date a business cycle peak or justify a trade. Inflation can rise during any activity state. Both estimates stand apart from the original year-ahead forecast and its grades.

## What was knowable on January 2, 2027?

[Statistics Canada's quarterly archive](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043101) reported 2026 Q3 real GDP growth of 0.545% on November 30. Of 27 earlier expansions with a known successor, 16 led to another expansion, six to slow growth and five to contraction. The [national all-items CPI](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000401) for November rose 2.358% year over year, released December 14. Four of 105 past readings at or below 3% were followed by readings above it.

| Next first estimate | Matched probability | Conditional 90% range |
|---|---:|---:|
| 2026 Q4 expansion | 58.9% | 43.8–72.9% |
| Slowdown | 22.0% | 11.1–35.2% |
| Contraction | 19.1% | 8.8–31.5% |
| Recovery | 0% | Ruled out by definition |
| December CPI above 3% | 4.6% | 1.9–8.3% |

Start checking December CPI on January 14 and Q4 GDP on February 24, 2027. These reminders use day 14 of the month after the CPI reference month and 55 days after quarter-end. Only a new observation with release evidence resolves a call. An unchanged publication leaves the forecast in place.

## Reconstruction

* For each [dated GDP edition](../disclosure/vintages.md) from 2012 Q3 onward, divide the latest real expenditure GDP level by the preceding level **within that edition**, subtract one and multiply by 100. The levels are seasonally adjusted annual rates. The growth rate is a quarterly percentage without annualization. Use the previous first print's sign even if subsequently revised. Only the opening observation uses its own edition for both rates.
* Below zero means contraction. The first nonnegative quarter following contraction means recovery. Otherwise growth below 0.4% means slowdown and growth of at least 0.4% means expansion. The slowdown label indicates low growth and can include acceleration. These are exploratory cutoffs. A negative quarter can be followed only by contraction or recovery. Elsewhere recovery is impossible.
* Separately compute the unrounded annual change of the unadjusted monthly CPI index, in percent, from January 2015. Pressure means strictly above 3%, with “normal” covering every other reading including deflation. The [2014 index base](../cpi/README.md) became available by the January 2015 release. Use dated [CPI tables](../signals/prices.md) through September 2026. Extend with [verified feed points](../execution/pulse.md) using their Toronto update dates. Latest table timestamps can postdate an initial release. Save the first local extension and stop on changed overlapping values. An undetected historical archive correction remains possible.
* At the close of each release day, count every adjacent transition through that release. Issue a call for the next observation after 12 quarterly or 36 monthly transitions. No later labels enter the call. The target period may already be underway. This is a retrospective replay with previously exposed outcomes. The label choices and smoothing were not preregistered.

Add half an observation per class to all historical successor counts and normalize for the frequency comparison. For the feasible comparison, drop impossible successors and normalize again. Inflation has no impossible successor. For each state, add four times its feasible probability to its count among transitions from today's state. Divide by the number of matched transitions plus four. With no matches this gives the feasible comparison exactly. Flag fewer than ten matches as sparse. The third comparator puts all mass on the current class, even when repeating recovery is impossible.

The ranges use the marginal beta distribution implied by these smoothed counts, with 10,000 deterministic draws per possible state. They assume stable independent transitions with the empirical prior held fixed. They omit uncertainty about the cutoff, prior and changes in the economy. Their coverage has not been verified. The structural zero for recovery reflects the prior expansion.

## Historical checks

Lower Brier scores are better. Sum squared errors across all four activity probabilities against the realized indicator vector. For inflation use the squared error of the pressure probability alone. Compare methods only within rows.

| Resolved targets | Sparse calls | Matched | Frequency | Feasible | Persistence |
|---|---:|---:|---:|---:|---:|
| 44 quarters, 2015 Q4–2026 Q3 | 25 | 0.604 | 0.702 | 0.599 | 1.273 |
| 106 months, Feb 2018–Nov 2026 | 10 | 0.099 | 0.259 | 0.259 | 0.075 |

Much of the apparent gain against historical GDP frequencies comes from excluding impossible outcomes. The matched loss minus feasible loss was +0.005, with a 90% resampling range of −0.026 to +0.036. For CPI the loss difference versus persistence was +0.024, range −0.010 to +0.069. Resample paired loss differences in circular blocks of four quarters or twelve months, truncate to original length and take the 5th and 95th percentiles of 1,000 draws. Few independent episodes limit inference.

Mean forecast versus observed shares were 50.3% versus 47.7% for expansion, 18.0% versus 18.2% for slowdown, 21.6% versus 20.5% for contraction and 10.1% versus 13.6% for recovery. Of five forecasts putting at least 50% on contraction, one was followed by contraction. The average probability of high inflation was 27.3% against 34.9% observed. Even the 71 forecasts below 25% averaged just 1.8% against 8.5% observed.

Moving the expansion boundary to 0.25% or 0.50% puts current expansion probabilities at 73.1% or 45.6%. Moving the inflation threshold to 2.5% or 3.5% gives 5.6% or 3.1% pressure. Each changes the event being predicted. Holding the labels fixed and using one or twelve prior transitions instead gives 59.2% or 58.4% expansion and 4.0% or 6.1% pressure. Neither adjustment overturns the baseline comparison.

## Repeat

Use a private archive root containing rolling-accounts, signal-run/volumes, disclosure-run/archives/early and signal-run/prices. Supply the execution feed as JSON or its data.js file and reuse the same external output directory.

```sh
python3 -B -m unittest studies.fit.pulse.test_regime
python3 -B -m studies.fit.pulse.regime "$archive" "$feed" "$out" --fetch
```

Omit `--fetch` to replay saved editions only. The online option checks for each subsequent quarterly release member, verifies the GDP vector and captures its levels and metadata. A missing member remains pending. Network or validation errors require a fresh check. Keep the original feed archive and GDP captures. The derived regime.json includes dates, unrounded probabilities, counts, calibration by probability band, paired score differences and sensitivity runs. The final row of each series remains ungraded.
