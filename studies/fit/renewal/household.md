# Canadian household liquidity inputs

Divide the stock of personal chequable deposits at chartered banks by nominal household final consumption expenditure in the same quarter. Both series use millions of current Canadian dollars. The denominator is already at a quarterly rate. The numerator uses March, June, September and December observations. The banking table now uses month-end calculations, and its footnote says the series used monthly averages before October 2020. The ratio therefore compares a quarter-final month's average balance with one quarter's spending during this sample. [Statistics Canada table 10-10-0116-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1010011601) · [Statistics Canada table 36-10-0124-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610012401)

| Measure | WDS vector | Minimum | Median | Maximum | 2013 Q4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Personal chequable deposits at chartered banks | 41552802 | 0.516 | 0.624 | 0.861 | 0.818 |
| Household total currency and deposits | 62693934 | 3.235 | 3.516 | 4.340 | 4.294 |
| Household Canadian currency and deposits | 62693935 | 3.156 | 3.408 | 4.142 | 4.103 |
| Household foreign currency and deposits | 62693936 | 0.044 | 0.118 | 0.197 | 0.191 |

The table reports quarters of expenditure over 68 observations from 1997 Q1 through 2013 Q4. The numerator for the first row is seasonally adjusted and captures a narrower banking perimeter. It excludes household banknotes and balances outside chartered banks. The broad household balance sheet series contain demand, savings and term deposits. Their domestic and foreign components sum to the published total in every captured quarter. The sources have different perimeters, so their difference does not identify less liquid household deposits. [Statistics Canada table 36-10-0580-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610058001) · [Guide to the Canadian System of Macroeconomic Accounts](https://www150.statcan.gc.ca/n1/pub/13-606-g/2016001/article/14621-eng.htm)

The proxy scales a model sensitivity for spending backed by available cash. The source reports sector totals and gives no distribution across households or amount available after upcoming obligations. Household final consumption expenditure includes imputed items such as owner-occupied housing services, so the ratio is a scale against national accounts expenditure. The calibration uses revised observations, with no reference periods after 2013 Q4. The publisher reports revisions and accounting changes in the banking series, including the conversion to IFRS during 2011. The capture leaves those observations as published.

Run from the repository root with the source capture outside Git. Omit `--offline` to fetch a new bounded capture into a new folder. The loader validates publisher metadata, observation periods and response fingerprints. `training_summary` gives each ratio's minimum, median and maximum. `quarterly` gives same-quarter levels and ratios, `sample` gives reference-period coverage, and `fingerprints` gives the SHA-256 of each saved response.

```sh
python3 -B -m studies.fit.renewal.household "$scratch/renewal/household" --offline
python3 -B -m unittest studies.fit.renewal.test_household -v
```
