# Do measured Canadian labour inputs improve the fiat model?

**Measured inputs made the fit worse overall.** The mean consumption growth error shrinks, but GDP growth moves further above the observed mean. The model loses most of the gap between consumption and GDP growth. Inflation goes from too high to too low. These are conditional historical simulations. The history of Canadian labour and productivity was revised long after many of the simulated dates.

## The same 19 quarters, 2015 Q1 through 2019 Q3

Canada uses first-published real household consumption (C) and real GDP (Y) changes and dated all-items CPI. Growth is quarterly, without annualization. The gap is C growth less Y growth, in percentage points. Inflation compares the quarterly average CPI with the same quarter a year earlier. Each simulated figure averages 128 histories. The two shock laws are the [original uniform and occasional-downturn specifications](../growing/README.md).

| Mean | Canada | Original uniform | With MFP, uniform | Original downturn | With MFP, downturn |
|---|---:|---:|---:|---:|---:|
| C growth, % | 0.540 | 0.732 | 0.700 | 0.721 | 0.678 |
| Y growth, % | 0.422 | 0.600 | 0.696 | 0.600 | 0.688 |
| Growth gap, pp | 0.118 | 0.131 | 0.004 | 0.121 | −0.010 |
| Four-quarter inflation, % | 1.652 | 2.020 | 0.756 | 2.009 | 0.719 |

Matching the mean can conceal missed turning points. For example, in 2017 Q2 Canada reported GDP growth of 1.095%. The uniform MFP run produced a mean decline of 0.116%. The next table compares the mean simulated path at each date with what Canada reported, in root mean squared percentage points. Even consumption, whose overall mean improved, was further off quarter by quarter.

| Dated error | Original uniform | With MFP, uniform | Original downturn | With MFP, downturn |
|---|---:|---:|---:|---:|
| C growth | 0.363 | 0.660 | 0.359 | 0.665 |
| Y growth | 0.425 | 0.758 | 0.433 | 0.767 |
| Growth gap | 0.391 | 0.400 | 0.398 | 0.409 |
| Inflation | 0.594 | 0.990 | 0.600 | 1.030 |

The original training window contains 70 quarterly growth rates through 2014 Q3 and 67 annual inflation rates. Both frozen control runs still meet **8 of 8** tolerances. Both multifactor productivity (MFP) runs meet **3 of 8**, covering the growth gap mean and standard deviation and the inflation mean. We kept the 0.20 percentage point absolute tolerance and 0.10 point Monte Carlo standard error limit on each statistic. This measures the effect of replacing the trend with observed inputs while holding the other fitted coefficients fixed. We did no new parameter search. These counts are correlated diagnostics, never a validation score for the 19 later quarters.

## What the new evidence reveals

| Mean year-over-year growth | Canada | MFP, uniform | MFP, downturn |
|---|---:|---:|---:|
| Real hourly pay | 0.685% | 1.109% | 1.080% |
| Real output per hour | 0.201% | 0.551% | 0.524% |
| Net capital stock per worker | −0.330% | −1.048% | −1.167% |
| Investment per worker | **−3.932%** | **+1.875%** | **+1.949%** |

The first two rows average 19 quarterly observations. Annual capital measures have only four changes, 2015 through 2018. Canada's real non-residential investment per employed person fell from about C$20,866 in 2014 to C$16,990 in 2016 and recovered to C$17,642 in 2018, all in 2017 dollars. The model missed that decline. Repeating the calculation with lagged employment gives −3.873% for investment and −0.270% for stock. The denominator timing has little effect on the sign or size of the discrepancy.

These comparisons use different populations and assets. Business output per hour excludes parts of the national economy. Employee wages exclude self-employment income. The model has a single productive asset, while the investment series covers non-residential assets across industries. Testing which sectors cut investment and how that affected credit and household income is a concrete next step. The discrepancy alone cannot identify why they cut it.

## How each series enters

- **[Employment, population aged 15+ and participation](workforce.md).** Population times participation times the share of the labour force employed reconstructs employment. This separates the contributions to growth without counting people twice. Employment is observed here. The model does not estimate how many people would choose to work under another currency.
- **[Business hours and jobs](productivity.md).** Multiply the employment index by the business hours-per-job index, then normalize at opening. This approximates changes in normal hours. A person may have several jobs and the two sources cover different sectors. From the lagged opening to the last training observation the proxy grew 23.81%, compared with 22.48% for business hours alone. Across the later growth window the figures were 7.30% and 8.76%.
- **[Multifactor productivity and labour input](mfp.md).** For year t use the annual change ending in t−2. Multiply the gross MFP ratio by (growth factor of compensation-weighted labour input divided by growth factor of unweighted hours) raised to 0.75. This adjusts for labour composition approximately. Convert to a quarterly factor by taking a fourth root. Annual inputs are held to the same growth rate within a year.
- **[Real output per hour](productivity.md) and [capital services](mfp.md).** An alternative uses the change in hours-weighted annual output per hour, divided by the growth factor of capital services per hour raised to 0.25. That removes an approximate capital-deepening contribution before applying the model's own capital. Both productivity alternatives contain GDP information. The annual basic-price and quarterly market-price data use different weights and revisions. In 2009 the two estimated contributions differed by about 1.39 annual log percentage points. They are related sensitivity cases.
- **[Real pay](wages.md) and [capital](capital.md).** Compare simulated hourly pay divided by the consumer price with monthly employee wages deflated by CPI before quarterly averaging. Compare the fourth-quarter net stock and the sum of four investment flows with their annual counterparts, each divided by annual mean employment. The model uses lagged workers in the main case. Pay, investment and the resulting stock remain endogenous, so the comparison can expose discrepancies. Simulated paid hours equal normal hours multiplied by actual production divided by potential. The model divides Fisher volume by these paid hours.

The [supply calculation](supply.py) removes the approximate output growth already generated by the household conversion factor, using the opening Fisher basket. Raise the remaining quarterly factor to 1/0.75 to obtain growth in efficiency per hour. The [common engine](model.py) produces potential proportional to (hourly efficiency × normal hours) raised to 0.75 times installed capital raised to 0.25. Realized production may differ because of orders, inventories and funding. Previous potential per normal hour enters wage setting. Aggregate sales plans and replacement investment respond to growth in total effective labour. The model permits both slack and overtime. Household demand, capital wear, allocation, credit settlement and prices use the same equations in every regime.

## Alternatives and monetary parity

| Specification | Training passes, uniform / downturn | Later GDP RMSE, uniform / downturn | Later inflation RMSE, uniform / downturn |
|---|---:|---:|---:|
| Original control | 8 / 8 | 0.425 / 0.433 | 0.594 / 0.600 |
| MFP with lagged hours | 3 / 3 | 0.758 / 0.767 | 0.990 / 1.030 |
| Output per hour net of capital deepening | 4 / 4 | 0.724 / 0.731 | 0.742 / 0.782 |
| Restore original training growth in effective labour | 5 / 5 | 0.889 / 0.897 | 0.388 / 0.406 |
| Remove residual technology innovations | 4 / 4 | 0.753 / 0.752 | 0.974 / 0.978 |
| Remove household conversion growth | 3 / 3 | 0.811 / 0.822 | 0.431 / 0.429 |
| Common inflation prior | 3 / 3 | 0.758 / 0.767 | 0.990 / 1.030 |
| Same-quarter hours | 3 / 3 | 0.544 / 0.537 | 0.979 / 1.021 |
| Geometric mean of four lagged hours levels | 3 / 3 | 0.675 / 0.683 | 1.032 / 1.072 |

The last two diagnostics followed inspection of the initial errors. Same-quarter hours give the simulation information about activity already realized. The centred case uses a single multiplier estimated from all training observations. Its average inflation comes close to Canada's, but simulated GDP growth averages about 0.98% per quarter. Removing the old technology innovations checks possible double counting. None of the changes restores the full fit.

Every scenario pairs fiat (F), Bitcoin (B) and an otherwise identical fixed-base twin (K) with the same dated inputs, draws and state resolution. B and K matched at every step. The original control uses a common +2% annual prior. In the main experiment fixed-base economies start with a −2% annual prior and retain it as the expectations anchor. Fiat retains +2%. Price changes and reserve scarcity feed back into beliefs. The common-prior control isolates monetary institutions from this assumed difference. To compare the supply change alone in Bitcoin, use that control against the original.

In the multifactor productivity runs, simulated Bitcoin inflation averaged −0.918% and −0.827%, respectively. Those values depend on the specification and on observed labour outcomes under Canadian fiat. There is no historical Canadian Bitcoin observation to validate them against. This study leaves G01 open and provides no basis to rank monetary systems.

## Reproduce

The [report](report.json) contains both shock laws, all nine scenarios, input fingerprints, paired differences, Monte Carlo standard errors, quarterly mean paths and discrepancies. Fixed-setting simulation errors omit data revisions, sampling of the Canadian observations and model uncertainty. For the main four development means, simulation standard errors range from 0.013 to 0.061 percentage points. Four-quarter inflation rates share underlying quarters.

Use the [existing archive instructions](../README.md#reproduce) for `CANADA_WDS` and `CANADA_CPI`. Set `scratch` to a fresh directory outside the repository. Use the reference Python environment, curl and pdftotext.

```sh
python3 -B -m unittest discover -s studies/fit/labour -t . -v
for provider in workforce productivity mfp wages capital
do
  python3 -B -m "studies.fit.labour.$provider" "$scratch/data/$provider"
done
python3 -B -m studies.fit.labour "$scratch/data" "$CANADA_WDS" "$CANADA_CPI" \
  "$scratch/histories.jsonl" > "$scratch/results.json"
```

Acquisition resolves metadata before observations. The last command runs offline and requires a fresh history filename. Preserve the capture manifests, original bytes and hashes outside Git. Check the report fingerprints before comparing a new retrieval. Statistics Canada can revise old observations. The 13 vectors contain 1,833 monthly, quarterly and annual observations. Monthly and quarterly coverage ends in 2019 Q3. Annual coverage ends in 2018. The crisis and later evaluation periods remain excluded.

Training uses study 1 worlds 46001–46128. Study 2 worlds 47001–47128 start from the same 1997 Q1 opening, cross 2014 Q4 and supply the 19 development quarters. The original [dated growth and CPI comparison](../growing/development.py) supplies the outcome definitions. Revised supply inputs do not establish historical availability. Quarterly productivity publication began in 2000 with backfilled history and normally follows quarter-end. Even one lag may be insufficient at the next quarter's opening. The exercise cannot establish forecasting performance.

All 13,824 arm histories completed. These repeat the same underlying worlds across conditions and currencies. A failed path withholds its entire scenario, law and window from aggregate comparison. The private archive records failures alongside successful pairs. See the [tests](test_replay.py) and [review log](../../../docs/REVIEWS.md).

Adapted from Statistics Canada, tables 14-10-0287-01, 36-10-0206-01, 36-10-0208-01, 36-10-0098-01, 14-10-0063-01 and 18-10-0004-01, retrieved December 29, 2026 UTC. See the source notes above for definitions and capture dates. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence).
