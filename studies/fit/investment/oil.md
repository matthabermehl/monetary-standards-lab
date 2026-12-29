# WTI spot price benchmark

The study uses the U.S. Energy Information Administration monthly West Texas Intermediate spot price at Cushing, Oklahoma, delivered through FRED as `MCOILWTICO`. It is measured in nominal U.S. dollars per barrel and is not seasonally adjusted. WTI provides a North American crude-price benchmark. Canadian producer revenues also depend on crude grade, location, transportation costs and the exchange rate. [FRED series](https://fred.stlouisfed.org/series/MCOILWTICO) · [EIA definition](https://www.eia.gov/tools/glossary/index.php?id=West+Texas+Intermediate+%28WTI+-+Cushing%29)

The capture contains 297 monthly prices from January 1995 through September 2019. The loader averages the three published months in each calendar quarter with equal weights. Equal weighting gives each month the same contribution regardless of the number of trading days. The result contains 99 quarters. Publisher values reflect the series available on the retrieval date. The export provides no observation-level publication date or first-release vintage. Use completed prior quarters for conditional calibration and replay. The resulting exposure measures association with a broad North American price, which reflects both supply and demand.

| Quarterly mean WTI, US$ per barrel | Price |
| --- | ---: |
| 2014 Q3 | 97.78 |
| 2014 Q4 | 73.16 |
| 2015 Q4 | 41.95 |
| 2016 Q1 | 33.18 |

WTI fell 66.1% between 2014 Q3 and 2016 Q1. Equal-month annual averages were US$93.26 per barrel in 2014, US$48.69 in 2015 and US$43.14 in 2016.

## Reproduce and verify

From the repository root, choose a new cache directory outside the checkout. Use Python 3.11 or later and curl.

```sh
python3 -B -m studies.fit.investment.oil /path/to/private/oil
python3 -B -m studies.fit.investment.oil /path/to/private/oil --offline
python3 -B -m unittest studies.fit.investment.test_oil -v
```

Acquisition reads the EIA definition before downloading the date-limited FRED CSV. The loader checks series identity, coverage, usable prices and source fingerprints. The private cache stores the unmodified responses and a manifest of exact URLs, SHA-256 fingerprints and UTC retrieval times. The monthly CSV captured on 2026-12-29 UTC had SHA-256 `a3cc1d785e27bf2420df0735d832bfd6eee0ace700fed64f51402df2623f06df`. Preserve the cache for exact replay. [Date-limited data export](https://fred.stlouisfed.org/graph/fredgraph.csv?id=MCOILWTICO&cosd=1995-01-01&coed=2019-09-30)

For a cross-check, request the EIA daily series `DCOILWTICO` through the same graph export with the start and end dates of each selected quarter. Group available quotes by calendar month, calculate their arithmetic means and compare with the published monthly values. The 2014 Q3 and 2016 Q1 daily calculations reproduced all six published monthly prices to the cent and both equal-month quarterly means. In 1995 Q1 the daily export contains blank observations, and averaging the three monthly means rounded to cents gives US$18.42 versus US$18.38 in the monthly series. Retaining full precision until the quarterly calculation gives US$18.43 from daily quotes. In 2019 Q3, averaging the rounded monthly values reconstructed from daily observations gives US$56.3733 versus US$56.3700 in the monthly series. The model uses the published monthly values throughout. [Daily series](https://fred.stlouisfed.org/series/DCOILWTICO)

Source data are labelled public domain with citation requested. U.S. Energy Information Administration, Crude Oil Prices: West Texas Intermediate (WTI) - Cushing, Oklahoma, retrieved from FRED, Federal Reserve Bank of St. Louis, December 29, 2026. [FRED terms](https://fred.stlouisfed.org/legal/terms/)
