# Why did Canadian investment fall in 2015 and 2016?

**The oil shock helps explain the first year. The model misses the breadth and persistence of the decline.** Canadian real non-residential investment per employed person fell 18.58% over two years. Recalibrated fiat with a lagged oil response produces a 1.67% decline under uniform shocks and a 1.57% decline under occasional downturns. Both predict growth in the second year. None of the eight calibration searches yielded a fit meeting the original requirements. G01 remains open.

## What happened in Canada

| Observed change | 2015 | 2016 | 2014 to 2016 |
|---|---:|---:|---:|
| All non-residential investment, C$bn | −33.342 | −31.262 | −64.604 |
| Direct oil and gas extraction, C$bn | −28.450 | −12.774 | −41.224 |
| All other industries, C$bn | −4.892 | −18.488 | −23.380 |
| Extraction share of the net decline | 85.33% | 40.86% | 63.81% |
| Total investment growth | −9.01% | −9.29% | −17.46% |
| Employment growth | +0.71% | +0.65% | +1.37% |
| **Investment per worker** | **−9.65%** | **−9.88%** | **−18.58%** |

These are annual flows in 2017 Canadian dollars, divided where indicated by average annual employment. [Industry data and definitions](sectors.md) cover all industries, including government. Applying the employment change first, the 2016 decline per worker breaks down into −0.65 percentage points from the denominator, −3.77 from direct extraction and −5.46 from everything else. Switching to the model's lagged employment gives −9.70% in 2015 and −9.73% in 2016. The denominator explains little of the discrepancy.

The [19 industry groups](industries.md) show how the contraction spread. Outside the entire mining, quarrying and oil and gas group, investment fell C$2.148 billion in 2015 and C$15.625 billion in 2016. Transportation and warehousing and manufacturing together accounted for C$8.010 billion of the second decline. Only information and cultural industries and education recorded increases outside the group that year. Suppliers and customers can still have exposure to oil.

In separate [regional and asset breakdowns](composition.md), Alberta accounted for 73.51% of the two-year national decline and engineering construction for 53.23%. These overlap the industry figures. The national and regional changes differ by C$4 million. We retain that difference unallocated.

[WTI at Cushing](oil.md) fell 66.1% from 2014 Q3 to 2016 Q1. The [Bank of Canada’s 2017 assessment](https://www.bankofcanada.ca/2017/03/getting-down-business-investment-economic-outlook/) discusses the pullback by oil producers and their suppliers, exchange rates, demand and the slow recovery outside resources. Its business investment measure has different coverage. Industry shares locate the recorded cuts. They cannot identify how much the oil price caused.

## Can the model reproduce the decline?

Each entry is a mean of 128 paths except the Canadian observations. Growth is the percentage change in the sum of four quarterly investment flows divided by annual mean workers. Two-year changes compare each path's 2016 level directly with 2014 before averaging. The main runs use the previous quarter's hours and employment.

| Investment per worker | 2015 | 2016 | 2014 to 2016 | 2017 | 2018 |
|---|---:|---:|---:|---:|---:|
| Canada | −9.65 | −9.88 | −18.58 | +1.64 | +2.16 |
| Previous parameters, uniform | +0.89 | +3.91 | +4.89 | −0.65 | +1.11 |
| Refitted without oil, uniform | +1.91 | +4.98 | +7.00 | +0.39 | +2.00 |
| **Refitted with oil, uniform** | **−2.05** | **+0.38** | **−1.67** | **+2.15** | **+4.65** |
| Oil fit with prices flat after 2014 Q2, uniform | +1.40 | +4.38 | +5.84 | −0.11 | +1.63 |
| Previous parameters, downturn | +0.91 | +4.62 | +5.62 | +0.00 | +1.81 |
| Refitted without oil, downturn | +1.90 | +5.23 | +7.24 | +0.65 | +2.27 |
| **Refitted with oil, downturn** | **−2.06** | **+0.50** | **−1.57** | **+2.29** | **+4.80** |
| Oil fit with prices flat after 2014 Q2, downturn | +1.39 | +4.49 | +5.95 | +0.03 | +1.78 |

Three comparisons answer different questions.

- **Change only later oil prices.** Holding WTI at its 2014 Q2 value preserves all inputs through the last training quarter. In the uniform run, observed WTI lowers simulated growth by 3.454 points in 2015 and 3.992 in 2016 relative to this control. The two-year difference is −7.515 points with a paired Monte Carlo standard error of 0.0065 points. Revised labour inputs remain fixed. Other channels through which oil could affect Canada are outside this comparison.
- **Disable the response from opening.** At the same fitted parameters, simulated 2016 growth is +5.112% without the oil response. Enabling it lowers growth by 4.729 points to +0.383%. This comparison also changes accumulated capital and financial conditions before the episode. Both runs model all-industry investment. Disabling the price response leaves the coverage of the Canadian benchmark unchanged.
- **Refit without oil.** This changes other parameters as well. Growth in 2016 is +4.983% under uniform shocks. The difference from +0.383% combines oil and recalibration.

### Why does the model still grow in 2016?

In the main uniform fiat run, rising potential output per worker adds **1.323 points** and a falling investment share of potential subtracts **0.939**, leaving **+0.383%** after rounding. At flat oil prices the share term adds 2.938 points. The economy starts from a tendency to invest more. The oil response has to overcome that increase before the model can generate a contraction.

| Model contributions, percentage points | 2015 | 2016 |
|---|---:|---:|
| Measured efficiency input after price conversion adjustment | −0.246 | +1.034 |
| Fitted hourly efficiency drift | +0.600 | +0.603 |
| Residual efficiency shocks | −0.033 | −0.103 |
| Normal hours per annual mean worker | +0.101 | −0.165 |
| Installed capital per annual mean worker | −0.087 | −0.047 |
| Change in investment as a share of potential | −2.384 | −0.939 |

The [accounting calculation](accounting.py) compares each quarter with the same quarter one year earlier. First hold the earlier investment share fixed. Split the change in potential per worker using the logarithmic mean of the two capacity levels per worker, with elasticities 0.75 for effective hours and 0.25 for capital. Then apply the share change at current capacity. Sum each of the six terms over four quarters and divide by last year's annual investment per worker. This split includes feedback from previous decisions. The share term includes all reasons the share changed. It cannot isolate an oil effect.

## Growth, inflation and calibration

The development window has 19 quarters, 2015 Q1 through 2019 Q3. C denotes household consumption and Y denotes GDP. Real growth is quarterly without annualization. The gap is C growth less Y growth in percentage points. Inflation is the four-quarter change in average CPI. The final columns measure the root mean square error of the mean path against Canada at each date, in percentage points.

| Fiat specification | Training passes of 8 | C, % | Y, % | Gap | Inflation, % | Y error | Inflation error |
|---|---:|---:|---:|---:|---:|---:|---:|
| Canada | — | 0.540 | 0.422 | 0.118 | 1.652 | — | — |
| Previous, uniform | 3 | 0.662 | 0.617 | 0.046 | 0.882 | 0.721 | 0.858 |
| No oil refit, uniform | 5 | 1.010 | 0.951 | 0.059 | 1.679 | 0.868 | 0.351 |
| Oil refit, uniform | 5 | 0.902 | 0.823 | 0.079 | 1.772 | 0.853 | 0.432 |
| Previous, downturn | 2 | 0.673 | 0.680 | −0.007 | 0.774 | 0.755 | 0.976 |
| No oil refit, downturn | 6 | 1.015 | 0.976 | 0.039 | 1.641 | 0.888 | 0.366 |
| Oil refit, downturn | 4 | 0.904 | 0.836 | 0.068 | 1.749 | 0.861 | 0.438 |
| Smoothed hours, oil refit, uniform | 5 | 0.864 | 0.767 | 0.097 | 1.709 | 0.759 | 0.443 |
| Smoothed hours, oil refit, downturn | 5 | 0.860 | 0.772 | 0.088 | 1.704 | 0.762 | 0.450 |

Recalibration brings inflation and the mean growth gap closer to Canada but increases the errors in consumption and GDP growth. Even with oil, the main uniform model's training standard deviations for C and Y are 0.891 and 1.054 against 0.457 and 0.627 in Canada. The mean inflation error in training is +0.327 points. In the downturn case, the standard deviation of the growth gap also misses tolerance. The training counts use fresh draws, so the previous parameters can give different results from the [earlier study](../labour/README.md). The prior replay on its original draws is unchanged.

### Design and limits

1. [Estimate the response](response.py) using only 16 annual changes from 1998 through 2013. Regress the change in the log ratio of extraction investment to other investment on the change in an annual oil signal, with an intercept. For each quarter, average the logs of the previous four quarterly WTI prices. Average those signals within a year. The slope is 0.5574. Multiplying by the average 1997–2013 extraction share of 0.1827 gives a first-order aggregate exposure of 0.10185. The coefficient is an association. The data include gas, and nominal US-dollar WTI omits exchange rates, local grades, transport costs and hedges.
2. Scale each quarter's planned investment by `exp(exposure × change in quarterly signal)`, once. Leave out the regression intercept. Previous realized investment relative to potential retains weight 0.95. The translation from annual observations to quarterly plans is an assumption. Production, payroll and funding still constrain delivery. The common engine has one productive asset and cannot represent project cancellations, sector-specific balance sheets or supply-chain propagation.
3. [Recalibrate fiat](fit.py) using the original 70 quarterly growth rates through 2014 Q3 and 67 four-quarter inflation rates. The fit targets means and sample standard deviations of C, Y, their gap and inflation. Each absolute error must be at most 0.20 points with Monte Carlo standard error at most 0.10. Use the [previous search design](../growing/README.md), three starts, two weightings and profiles. Search a quarterly hourly-efficiency drift from −0.002 to +0.006 and technology, demand and cost shock scales from zero up to 0.012, 0.006 and 0.012. All eight lowest-loss diagnostics select +0.002 drift. It can absorb measurement and model errors.
4. Each of the four main searches combines one shock law and one oil rule. The 1,494 candidate records all failed. Excess volatility prompted four additional searches using geometric averages of the preceding four worker and hours levels, already a sensitivity in the earlier study. None of those 1,405 records passed either. Keep the setting with the lowest equal-domain search loss in each specification for diagnosis. All 197,632 distinct within-search fiat histories completed. The two hours conventions remain separate.
5. Use study 1 worlds 61001–61032 for search and 61033–61064 for recheck. On new draws, use 62001–62128 for training comparisons and study 2 worlds 63001–63128 for development. All histories start in 1997 Q1. Development runs cross 2014 Q4 before scoring later quarters. Pair world IDs within each contrast. The 16,896 arm histories across runs reuse shocks. They represent simulations of one historical episode. All completed. Failures withhold the affected summaries and contrasts.
6. Omitting one annual change at a time gives slopes from 0.409 to 0.629. With the main uniform fit these give two-year changes from +0.63% at low exposure to −2.77% at high exposure. This range measures sensitivity to influential years. Simulation errors and these checks do not capture model uncertainty or data revisions. The episode was known before the study was designed. Labour inputs use revised observations. This is a retrospective conditional exercise with no test of real-time forecasting or later held-out periods.

### Bitcoin parity

Fiat, Bitcoin and a fixed-base twin use the same inputs, calibrated coefficients, labour, investment response, shocks, production, pricing, bank bookkeeping and expectations feedback. The funding rules differ by regime. The main Bitcoin and twin cases start with and retain a −2% annual expectations anchor. Fiat uses +2%. An additional common-prior run gives all three +2% and leaves the paired fiat results unchanged. Bitcoin and its twin matched at every step.

With the oil refit, Bitcoin investment per worker changes by −2.28% and +0.18% in the uniform run, and by −2.30% and +0.29% under downturns. Both share the second-year miss. These paths condition on labour outcomes observed under Canadian fiat. Canada supplies no Bitcoin historical benchmark. The experiment offers no basis for ranking monetary systems.

## Reproduce

Use the reference Python environment with the draw-generator dependencies, curl and pdftotext. Follow the [growth and CPI instructions](../README.md#reproduce) for `CANADA_WDS` and `CANADA_CPI` and the [labour instructions](../labour/README.md#reproduce) for `$scratch/data`. Keep `scratch` outside the checkout. The next commands acquire the additional sources and replay each capture offline.

```sh
for provider in sectors industries composition oil
do
  python3 -B -m "studies.fit.investment.$provider" "$scratch/external/$provider"
  python3 -B -m "studies.fit.investment.$provider" "$scratch/external/$provider" --offline
done
python3 -B -m unittest discover -s studies/fit/investment -t . -v
```

To regenerate both calibration files and every candidate archive, use new destinations. The default worker count is one. The example runs four independent searches at a time.

```sh
mkdir "$scratch/fits"
for hours in lagged smooth_hours
do
  python3 -B -m studies.fit.investment.fit "$scratch/data" "$scratch/external" \
    "$CANADA_WDS" "$CANADA_CPI" "$scratch/search-$hours" --hours "$hours" --jobs 4 \
    > "$scratch/fits/$hours.json"
done
python3 -B -m studies.fit.investment "$scratch/data" "$scratch/external" \
  "$CANADA_WDS" "$CANADA_CPI" "$scratch/investment.jsonl" --fits "$scratch/fits" \
  > "$scratch/investment.json"
```

Omit `--fits` and the search loop to use the committed [lagged](lagged.json) and [smoothed](smooth_hours.json) summaries. Preserve raw responses, retrieval receipts, candidate histories and per-world records outside Git. Revised or reserialized inputs may have different fingerprints. Compare them before interpreting results.

The [report](report.json) contains the historical breakdown, matched denominators, estimates, Monte Carlo errors, dated paths and training tests. Under `paired` each entry subtracts the named control from `with_oil` at the same settings for hours and shock law. The two refits have their own parameters and use common draws. The [review log](../../../docs/REVIEWS.md) records the internal audits.

Adapted from Statistics Canada tables [36-10-0096-01](https://doi.org/10.25318/3610009601-eng) and [36-10-0098-01](https://doi.org/10.25318/3610009801-eng), retrieved December 29, 2026 UTC, and the sources in the earlier Canadian studies. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence). Oil prices from the [US Energy Information Administration via FRED](https://fred.stlouisfed.org/series/MCOILWTICO).
