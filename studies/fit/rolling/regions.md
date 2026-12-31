# Regional housing commitments and resource earnings

Alberta's housing starts fell 39.6% from 2014 to 2016. Completions fell 3.3%. Ontario's starts rose 26.7% and completions rose 15.5%. Those gaps distinguish new builder commitments from work already underway. British Columbia starts rose 47.6% and completions rose 12.3%. These unit counts measure a different outcome from capital expenditure. Over the same period, Ontario's real residential investment rose 16.1% and Alberta's fell 15.3%. Real business investment in non-residential structures and equipment was roughly flat in Ontario and fell 44.2% in Alberta.

The [CMHC 2015 annual report, p. 13](https://publications.gc.ca/collections/collection_2016/schl-cmhc/NH1-1-2015-eng.pdf#page=13) and [Toronto outlook, fall 2015, p. 2](https://publications.gc.ca/collections/collection_2015/schl-cmhc/nh12-58/NH12-58-2015-2-eng.pdf#page=2) describe the split and the backlog of high-rise units. The [2015 National Energy Board review](https://neb-one.gc.ca/en/data-analysis/energy-markets/archive/energy-market-dynamics/2015/index.html) reports both oil project deferrals and higher production from completed phases. Regional investment is an independent diagnostic in this study. The model predicts housing unit decisions only.

## Rolling replay of housing units

Compare four mechanisms with controls. Each development quarter opens with the observed prior quarter's commitments and income signal. Starts use the same calendar quarter a year earlier as a base and trained responses to year-over-year starts and resource income through the preceding quarter. The pipeline specification adds growth in the opening under-construction stock. All coefficients are fitted by weighted least squares using target quarters through 2013 Q4. The weight is the corresponding seasonal base of starts. Regional models share coefficients and predict from province-specific inputs. Pooled models use the ten provinces as one region. Include a seasonal-naive baseline that repeats the unit flows of the same quarter last year subject to the opening stock constraint.

Each quarter completes homes from the opening under-construction stock. The pipeline variant uses last year's same-season completions divided by that quarter's opening stock to estimate the current completion rate. Existing commitments can complete even if starts stop completely. The control repeats last year's same-season completions subject to capacity. The alternate frozen-hazard control estimates regional seasonal completion rates in training and carries them unchanged into development. The closing model stock equals opening stock plus starts less completions. The published stock and flow observations do not satisfy that identity exactly in 181 of 190 region-quarters. The largest absolute adjustment is 928 units. The projection includes no balancing adjustment.

### Errors over 2015 Q1–2019 Q3

| Specification | National starts MAE | Completions MAE | Under construction MAE |
|---|---:|---:|---:|
| Seasonal naive | 3,502 | 2,969 | 5,371 |
| Pooled | 3,767 | 2,969 | 5,374 |
| Pooled with pipeline | 3,730 | 3,404 | 4,783 |
| Regional direct resource receipts | 3,666 | 2,969 | 5,297 |
| Regional with pipeline | 3,679 | 3,127 | 4,693 |
| Regional with trade and grants | 3,670 | 2,969 | 5,297 |
| Regional with trade, grants and pipeline | 3,683 | 3,127 | 4,700 |
| Regional with trade, grants and fixed completion rates | 3,683 | 23,717 | 23,228 |

Errors are mean absolute differences in units across 19 national quarterly totals. The more detailed estimates improve under-construction stock and miss more completions. The seasonal-naive baseline has the lowest national starts MAE. Fixed seasonal completion rates estimated before 2014 produce a large completion bias. Construction mix, survey changes, project delays and financing may all affect the relationship between total housing under construction and completions. The pooled and regional oil coefficients also disagree in sign. The fitted coefficients are descriptive associations in this information set.

## Trade and fiscal channels

[Kilian and Zhou](https://www.bankofcanada.ca/2018/11/staff-working-paper-2018-56/) describe how resource income reaches provinces through domestic supply chains and public finances. To test the mechanism, price one fixed basket of mineral fuel exports in Alberta, Saskatchewan and Newfoundland and Labrador by the lagged WTI index. The export baskets and provinces' GDP scales are 2010–2013 averages. The WTI index divides by the mean quarterly WTI price over the same 16 training quarters. The scenario pays 25% of export income to interprovincial suppliers and allocates 10% through a pooled royalty and grant channel. Their weights are observed all-product bilateral flows to resource provinces and the provincial distribution of federal current transfers. Typical oil supply chains, actual royalty arrangements, federal grant entitlements, currency movements and hedging can differ substantially from these assumptions. The rates are sensitivity assumptions. Individual source, supplier, recipient and remaining exporter balances settle exactly in integer dollars.

Halving the oil price at fixed volume reduces gross receipts credited to Alberta by 9.68% of its GDP scale in the direct case. With trade and grant payments active, the gross receipts exposure becomes 6.64% for Alberta and 0.79% for Ontario. The national gross receipts loss is identical. These ratios measure cash exposure to a change in export receipts. Canadian GDP and net economic income are separate quantities. Separate trade-only and grant-only controls appear in [the report](regions-report.json). The modest changes in historical errors do not establish these assumed channels as quantitatively important for housing starts. The counterfactual illustrates their funded transmission under the chosen assumptions.

## Sources and replay

Capture 103 series with 3,303 observations from authorized public sources. Raw responses, coordinate discovery, request fingerprints and retrieval times stay outside the repository. The sample uses unadjusted all-area and total-unit [CMHC housing counts, table 34-10-0135-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3410013501) from 1997 Q1 to 2019 Q3. Verify WDS quarter-start and corresponding raw quarter-end month coding. Source Canadian totals cross-check the sum of provinces in 2014–2016. Match the 2015 Canada total of 195,535 and the 2014 total of 189,329 to the 2015 CMHC annual report. Estimate the trading and grant weights using nominal millions of Canadian dollars from [trade table 12-10-0088-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1210008801) and [government accounts table 36-10-0450-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610045001) for 2010–2013. Take nominal provincial GDP for 2010–2013 and a diagnostic of annual residential and business capital formation volumes for 2014–2018 from [expenditure table 36-10-0222-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610022201). Provincial growth comparisons divide levels within the same province and measure without aggregating chained-dollar levels across provinces. Use the existing [WTI capture](../investment/README.md) for the oil price.

The comparison conditions on lagged, currently revised housing data and training-period exposures. The 2010–2013 exposure averages are fixed retrospective descriptions of the network even for training dates before 2010. A real-time forecast would need trade, fiscal and housing vintages, observation release dates, and origin-specific estimation. All outcomes end by 2019 Q3. The 2014 bridge supplies lagged states. The operating model here is independent of the long-duration fiat simulator and leaves its existing Canadian results intact.

From the repository root with NumPy installed and both sources available outside the checkout, run:

```sh
python -B -m studies.fit.rolling.regions_data /path/to/private-regional-cache --capture
python -B -m studies.fit.rolling.regions /path/to/private-regional-cache /path/to/private-oil-cache
REGIONAL_CAPTURE=/path/to/private-regional-cache REGIONAL_OIL=/path/to/private-oil-cache \
  python -B -m unittest studies.fit.rolling.test_regions -v
```

Use the oil replay described in the investment study to reproduce the exact series. An uninterrupted metadata capture can be reused when a data request fails. Offline reads verify every response against its request and capture receipt. Tests validate cash and construction identities, out-of-range period rejection, no dependence on the target quarter's inputs, and published aggregate results when both captures are available.
