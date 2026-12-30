# Canadian project renewal and operating credit

**The revised fiat model comes close to Canada's average growth in 2015 Q1–2019 Q3 under uniform shocks. It still fails the historical test.** Quarterly GDP swings are too large, inflation averages about 0.41 points above Canada and investment per worker rises during Canada's decline. None of 510 candidates met the training requirements. No conclusion about which monetary standard performs better follows.

The experiment gives ten businesses staggered [project decisions and separate maintenance needs](projects.md). Lenders assess [today's invoices, expected receipts and the next payment](underwriting.md). Both monetary systems use the same model, Canadian inputs, loan and production rules, learning mechanism, settings and shocks. The comparisons also vary the reserve signal, [household liquidity target](household.md), [conversion estimate and annual productivity lag](measurement.md). See the [reproduction instructions](methods.md), [calibration](calibration.json), [full report](report.json) and [independent checks](../../../docs/REVIEWS.md).

## Could firms finance current orders and keep investing?

The first two questions were whether investment could restart after a bad quarter and whether firms could finance current orders. The table compares the same 128 uniform-shock histories at the new settings. A shutdown means zero national investment in at least one of the 19 scoring quarters. The investment column compares mean investment per worker in 2016 and 2014 across all histories.

| Project rule | Lending rule | Shutdown histories | 2014–16 investment change | GDP growth per quarter | Four-quarter CPI |
|---|---|---:|---:|---:|---:|
| Earlier | Earlier | 115 | −2.44% | −0.781% | −5.971% |
| New | Earlier | 67 | −32.42% | −1.026% | −8.574% |
| Earlier | New | 0 | −1.79% | +0.552% | +0.475% |
| New | New | 0 | +2.26% | +0.419% | +2.067% |

Current-order finance also eliminated scored shutdowns under downturn shocks with either project rule. Keeping the older lending package produced 57 shutdown histories with earlier projects and 48 with new projects. Restarting investment and reproducing Canada's decline are different tests.

In the full uniform fiat design, an average of 138,197 project lots wait at quarter end and 161,150 lots of worn equipment remain unreplaced. These measures overlap. Replacement absorbs 97.4% of installed lots. Lenders cut 3.72% of requested operating credit at the receipt test. Firms lose another opportunity to invest when they cannot pay for approved equipment, with 234,161 lots denied for cash per history over the 19 quarters. The average household deposit balance is 54.9% of nominal quarterly potential. All 180 positive bills per history in the 18 linked payment quarters were paid. The stressed forecast totals 1.340 trillion nominal ticks on average, versus 0.986 trillion due and collected. The difference largely reflects repayment of operating lines before the next bill.

## Did fiat track Canada?

| 2015 Q1–2019 Q3 averages | Real consumption | Real GDP | Consumption less GDP | Four-quarter CPI |
|---|---:|---:|---:|---:|
| Canada | 0.540% | 0.422% | +0.118 pp | 1.652% |
| Previous model, uniform | 0.773% | 0.957% | −0.184 pp | 2.071% |
| Revised, uniform | 0.536% | 0.419% | +0.117 pp | 2.067% |
| Previous model, downturn | 0.444% | 0.557% | −0.114 pp | 7.526% |
| Revised, downturn | 0.617% | 0.535% | +0.082 pp | 2.058% |

Growth is quarterly. Earlier models use their own settings on these same new shocks. The dated errors below are root mean squared errors of the average paths, in percentage points. The model often puts growth in the wrong quarters even when the averages agree.

| Dated error | Consumption | GDP | Gap | CPI |
|---|---:|---:|---:|---:|
| Previous, uniform | 0.573 | 0.939 | 0.529 | 2.795 |
| Revised, uniform | 0.558 | 1.724 | 1.747 | 0.560 |
| Previous, downturn | 0.564 | 0.804 | 0.485 | 6.207 |
| Revised, downturn | 0.587 | 1.379 | 1.292 | 0.552 |

Canada's real nonresidential investment per worker fell 9.65% in 2015 and 9.88% in 2016, or 18.58% over both years. The model's broader investment measure has positive 2014 bases in all 128 fiat histories under each shock law. The mean of individual two-year growth rates is **+2.27%** under uniform shocks and **+5.63%** under downturn shocks. Growth in the mean levels is +2.26% and +5.58%. Extraction alone contributes −10.99 points in Canada versus +2.96 and +3.43 points in the simulations. The [coverage mismatch](measurement.md#investment-coverage) limits the comparison.

## Why the calibration failed

We evaluated 259 uniform and 251 downturn candidates across 34,176 fiat paths including sensitivity probes. Both selected diagnostics meet only the mean-gap and inflation-volatility checks on both batches. The uniform search takes drift to the lower boundary and technology and demand shock scales to zero. The downturn search takes the cost shock scale to zero. These are weak foundations for extrapolation.

| Training through 2013 Q4 | Canada, mean / SD | Uniform, mean / SD | Downturn, mean / SD |
|---|---:|---:|---:|
| Quarterly consumption growth | 0.749 / 0.463 | 0.403 / 0.775 | 0.486 / 0.809 |
| Quarterly GDP growth | 0.636 / 0.639 | 0.299 / 2.088 | 0.368 / 2.136 |
| Quarterly growth gap | 0.113 / 0.631 | 0.103 / 1.768 | 0.119 / 1.849 |
| Four-quarter inflation | 1.940 / 0.919 | 1.556 / 0.948 | 1.657 / 0.963 |

The table uses 128 fresh histories per law. Rates are in percent, differences and standard deviations in percentage points. The [opening balance sheet and first payroll](diagnosis.md) explain a large part of the volatility. The first simulated quarter alone drops about 10% when suppliers face the new receipts test. Removing four quarters for diagnosis still leaves GDP growth volatility above twice the Canadian rate.

## What happened under fixed settlement reserves?

| Fixed-stock beliefs and signal | Uniform CPI | Downturn CPI | Uniform zero-investment quarters out of 19 | Downturn zero-investment quarters out of 19 |
|---|---:|---:|---:|---:|
| −2% prior, change in reserve pressure | −18.71% | −17.21% | 19.00 | 18.44 |
| −2% prior, pressure level | −0.18% | −0.57% | 0.00 | 0.00 |
| −2% prior, no pressure adjustment | −20.03% | −19.39% | 19.00 | 18.87 |
| +2% prior, change in pressure | −11.10% | −10.91% | 12.70 | 12.98 |

The main Bitcoin scenario has no qualifying project requests in any uniform scoring quarter. Expected deflation makes financing expensive in real terms. The [threshold check](diagnosis.md#why-fixed-stock-investment-can-stop) shows why even urgent replacement fails before a lender decides. Positive GDP growth reflects recovery in utilization while installed capital falls. The level rule keeps adding a positive adjustment to expected inflation while loans sit below four times reserves. Switching to the change rule removes that repeated signal. These feedbacks are strong enough to reverse the shutdown finding. Neither rule is established as an empirical description of a Bitcoin economy.

All 128 uniform Bitcoin histories have zero investment in 2014, so growth from that year is undefined. In the downturn case, 72 have zero bases. The other 56 average −94.21% growth, while mean levels across all 128 fall 56.15%. Both fixed-stock labels match exactly, including partial histories.

## Measurement sensitivities and failures

Changing annual productivity to the prior reference year takes the fiat investment change in mean levels to +1.13% and −2.91%. Restoring the previous conversion estimate gives +2.51% and +5.16%. The shorter lag uses revised data and can precede publication. The new conversion estimate uses reference quarters only through 2013.

The old household cash target is especially consequential. It raises the desired balance from 36.18% to 80% of quarterly potential while keeping opening balances fixed. Principal losses exhaust bank equity in all 128 uniform fiat paths and 45 of 128 downturn fiat paths. Both fixed-stock labels fail in every path under that control. All 685 failures among 11,520 scheduled arm histories occur in this sensitivity. The report withholds its aggregate comparisons, including the 83 surviving downturn fiat paths. The proxy for spendable balances remains uncertain.

## Next tests

1. Reconcile opening working capital with payroll and enforceable receivables before the first simulated quarter. Compare with this imposed opening on every original date and retain the full scoring window.
2. Separate production responses to lagged sales and inventory shortfalls. Test whether both channels amplify the same burst of deferred orders. Track replacement against expansion and the extraction response.
3. Test the inflation learning rule against independent expectations data. Trace the interaction between real borrowing costs, nominal debt and delayed investment under both reserve signals.
4. Separate transaction balances from longer-term savings, and align the simulated asset categories with published investment measures before interpreting the decline.
