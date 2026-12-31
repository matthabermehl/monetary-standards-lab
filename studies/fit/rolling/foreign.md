# Canada’s purchasing power and American demand

In the revised national accounts, real GDP rose **1.37%** from 2014 Q2 to 2016 Q2, real gross domestic income (GDI) fell **1.76%** and real gross national income (GNI) fell **1.35%**. The export-to-import price ratio fell **8.99%**. Real business investment in non-residential structures, machinery and equipment fell **21.26%**, while aggregate import volumes grew **0.38%**. The last two figures measure different uses of imports and should not move one-for-one. In 2015 Q1 by itself, the published terms-of-trade contribution was **−0.921 percentage points**. Real GDP fell **0.52%** and real GNI fell **1.45%** on the same unannualized basis. Revisions and annualization account for differences with the contemporary Statistics Canada article. [Table 36-10-0105-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610010501) · [Table 36-10-0104-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610010401) · [2016 analysis](https://www150.statcan.gc.ca/n1/pub/11-626-x/11-626-x2016066-eng.htm)

Real GDP measures production volume. Real GDI incorporates the change in what that production can buy, including changes in the terms of trade and in the prices of traded goods relative to domestic absorption. Real GNI also incorporates net primary income paid to or received from abroad. The simulation diagnostic uses average adjacent-quarter export and import shares, their relative log price changes, and the consumption price index as the domestic benchmark. It measures a first-order trading gain and carries no claim to reproduce official GDI or GNI. The model would need a broader domestic expenditure deflator and explicit cross-border wages, investment income and other primary income accounts for that comparison. [Statistics Canada national accounts guide](https://www150.statcan.gc.ca/n1/pub/13-606-g/2016001/article/14622-eng.pdf#page=28)

## Does U.S. expenditure composition matter?

The Bank of Canada’s foreign activity research distinguishes investment and private spending from the broader measure of U.S. production. Imports and equipment volumes enter this experiment as two overlapping proxies for foreign expenditure relevant to Canadian exports. The Bank’s richer index considers mutually exclusive categories of final demand and activity outside the United States. [Morel, *A Foreign Activity Measure for Predicting Canadian Exports*](https://publications.gc.ca/collections/collection_2012/banque-bank-canada/FB3-4-2012-1-eng.pdf#page=14) · [*Global Real Activity for Canadian Exports*](https://www.bankofcanada.ca/wp-content/uploads/2017/01/sdp2017-2.pdf#page=6)

Each fit uses year-over-year log growth, an intercept and two-quarter-lagged predictor reference periods. The export fits include the same CAD/USD control. Estimate coefficients with the 62 training targets from 1998 Q3 through 2013 Q4, use 2014 as a bridge, and evaluate the 19 development targets from 2015 Q1 through 2019 Q3. These are revised reference-period observations and conditional historical fits. The predictor lag provides a plausible information delay under the usual release schedule. It does not reconstruct the data vintage available to forecasters at the time. Root mean squared errors and biases below are in year-over-year log percentage points.

| Target | Lagged predictors | RMSE | Forecast minus observed |
|---|---|---:|---:|
| Canadian real exports | U.S. GDP and CAD/USD | 2.08 | −0.64 |
| Canadian real exports | Add U.S. real imports | 2.04 | −0.50 |
| Canadian real exports | Add U.S. real equipment investment too | 1.96 | −0.47 |
| Canadian real business structures, machinery and equipment | Canadian real GDP | 9.97 | +6.95 |
| Same investment measure | Canadian real GDP and terms of trade | 7.78 | +5.52 |
| Same investment measure | Canadian real GNI | 8.59 | +5.96 |

The export improvement is small and the 19 errors overlap because their targets compare levels one year apart. The expanded export model estimates coefficients of +2.17 for U.S. GDP, −0.22 for U.S. real imports and +0.13 for U.S. real equipment investment. The imports coefficient is conditional on the other predictors. Imports include Canadian exports, GDP contains investment, and omitted markets and common shocks can drive the estimates. These are predictive associations.

## What changes inside the simulation?

The implementation runs six matched variants with the PR #19 opening, parameters and training rules. The fitted U.S. GDP case replaces the inherited GDP signal with the centred fitted GDP contribution. The components case also includes imports and equipment. The price case replaces the U.S. GDP deflator signal with the published Canadian import deflator converted to implied USD prices and indexed to 1997 Q1. The original model's exchange rate response and pass-through still apply. The income case scales intentions for new commercial expansion with a terms-of-trade multiplier. Take the fitted investment response to a prior annual change in the terms of trade and divide its log effect by four to express it at a quarterly frequency. This is a sensitivity rule and the sales, approval, finance and installation checks still apply. The combined case adds all three changes. It leaves GDP accounting and residential financing rules in place.

A trace of four paired worlds per shock law shows why better expenditure inputs can have no aggregate effect. In all **152** scored world-quarters, the components specification changed the demand index and the energy, non-energy and education split of export orders. Aggregate orders nevertheless reached the same funding limit in both branches on every date and cleared in full. Compute the limit by adding spendable foreign CAD and current import payments, subtracting the investor earmark, and dividing by the goods quote with integer rounding down. The cap links aggregate exports to import proceeds and the inherited foreign balance even when U.S. demand changes. The mechanism imposes a stronger connection between the current domestic import bill and foreign ability to buy Canadian output than the observed economy requires. The probe measures the given trade closure. It leaves evidence about foreign-bank funding, credit and currency settlement open.

The replay also records simulated terms of trade from the producer-to-import price ratio. PR #19 settles exports at the domestic producer quote and treats all import purchases as household spending. Giving imported equipment and intermediate goods separate buyers, and making export prices distinct from domestic quotes, could change the incidence of the shock. The export composition signals do not independently identify what happened to Canadian producers' margins or changes in U.S. demand for specific products.

## Structural replay results

All 768 paths completed across six cases, two shock distributions and separate training and development samples of 32 worlds each. Every case passes the same two of eight training checks as the unchanged reference. The table gives the uniform experiment. The downturn experiment yields the same substantive result. Export, GDP and inflation errors are root mean squared errors in percentage points. Investment is the percentage change in annual installations of business structures and equipment per employed person from 2014 to 2016. The observed change was **−23.25%**. [PR #19 fiscal reproduction](../fiscal/README.md#what-the-backtest-gets-right-and-wrong)

| Case | Real exports q/q RMSE | Real GDP q/q RMSE | Annual inflation RMSE | Business investment per worker |
|---|---:|---:|---:|---:|
| PR #19 reference | 2.123 | 0.693 | 1.239 | −5.76% |
| Fitted U.S. GDP | 2.123 | 0.693 | 1.239 | −5.76% |
| U.S. expenditure components | 2.123 | 0.693 | 1.239 | −5.76% |
| Canadian import prices | 2.130 | 0.750 | 1.528 | −5.73% |
| Terms of trade in investment intentions | 2.122 | 0.693 | 1.241 | −6.01% |
| All changes combined | 2.130 | 0.750 | 1.528 | −5.99% |

The terms of trade alone shifted simulated business investment per worker by about −0.25 percentage points, from −5.76% to −6.01%. Changing the import-price series moved mean quarterly terms-of-trade growth from −0.305% to −0.113%, closer to Canada's −0.090%. The quarterly terms-of-trade RMSE still rose from 1.94 to 2.08 points, and annual inflation bias fell from −0.71 to −1.41 points. These opposite results are reasons to retain the comparison and leave Canadian validation open. [Aggregate results](foreign-report.json)

## Reproduce the study

Run with Python and the project’s NumPy draw dependencies from the repository root. Use the fourteen PR #19 paths in the order given in the [fiscal reproduction instructions](../fiscal/reproduction.md). Keep these and the new raw responses outside the checkout.

```sh
python -B -m studies.fit.rolling.foreign_data /path/to/private-foreign-inputs
python -B -m studies.fit.rolling.foreign_data /path/to/private-foreign-inputs --offline
python -B -m unittest studies.fit.rolling.test_foreign -v
python -B -m studies.fit.rolling.foreign_replay "$@" \
  /path/to/private-foreign-inputs /path/to/new-private-foreign-replay \
  --worlds 32 --jobs 4 > /path/to/private-foreign-report.json
```

Use the same file paths for an offline reconstruction. The captures validate exact series identities, coordinate labels, declared units, observation calendars and response fingerprints. The program validates the old parameters against the old training signature, then applies the amended inputs. A forecast wrapper can freeze the added inputs at the latest admissible reference quarter with `available_through`. A wrapper still needs to freeze the existing inputs and enforce the originating data vintage. The statistical study does not reselect the cases based on development performance.

Statistics Canada national income vectors provide GDP, GDI, GNI, the terms of trade and the published terms contribution with 2017 index base where applicable. National expenditure vectors supply current and chained 2017 CAD import values and chained real Canadian business structures, machinery and equipment, all at seasonally adjusted annual rates. The American components use [BEA real imports of goods and services](https://fred.stlouisfed.org/series/IMPGSC1) (billions of chained 2017 USD at seasonally adjusted annual rates) and [BEA business non-residential equipment investment](https://fred.stlouisfed.org/series/Y033RA3Q086SBEA) (seasonally adjusted chain quantity index 2017=100). The official total private non-residential investment series starts in 2007 and does not support the intended training window. The original PR #19 archives supply [U.S. real GDP](https://fred.stlouisfed.org/series/GDPC1), real total Canadian exports, and nominal CAD/USD. The new series cover exactly 1997 Q1 through 2019 Q3. Two separate source captures on December 30, 2026 local time matched all 910 new observations. The dates on the current editions identify revisions, while the calendar recorded here bounds reference periods. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
