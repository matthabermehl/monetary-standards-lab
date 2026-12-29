# Canadian all-items CPI archives

The training input is Statistics Canada’s January 2015 issue of *The Consumer Price Index*, released February 26, 2015, before the March 1 training freeze. Table 5 on PDF page 27 identifies Canada’s all-items index, not seasonally adjusted, with reference base 2002 = 100 and CANSIM vector 41690973. The training extract contains 213 monthly levels from January 1997 through September 2014 and yields 71 quarterly levels. The snapshot certifies that the history was available on February 26, 2015. Earlier first-release dates are outside this extract. [Dated catalogue record](https://www150.statcan.gc.ca/n1/en/catalogue/62-001-X2015001) · [Archived HTML table](https://www150.statcan.gc.ca/n1/pub/62-001-x/2015001/t040-eng.htm) · [Government of Canada publication copy](https://publications.gc.ca/collections/collection_2015/statcan/62-001-x/62-001-x2015001-eng.pdf)

The development extract uses the current-month column of Table 1 in 57 dated issues of *The Daily*. It covers January 2015 through September 2019. Each quarterly development mean becomes available on the release day for its third month. The 2014 quarters serve as lagged inputs and retain the February 26, 2015 snapshot date. The development freeze excludes 2019Q4 because December's CPI was scheduled for January 22, 2020. [First development issue](https://www150.statcan.gc.ca/n1/daily-quotidien/150226/t150226a001-eng.htm) · [Last included table](https://www150.statcan.gc.ca/n1/daily-quotidien/191016/t001a-eng.htm) · [December release date announcement](https://www150.statcan.gc.ca/n1/daily-quotidien/191218/dq191218a-eng.htm)

The release calendar follows published schedules and is checked against the dated companion tables. Every table identifies the same coverage and index scale. Each report’s previous-month and prior-year observations must agree with the values already in the archive. Canada’s unadjusted monthly levels retain seasonal price movements. Each quarter uses the arithmetic mean of three monthly levels, with equal weight for each month and no partial-quarter means, interpolation or seasonal adjustment. [2015 schedule](https://www150.statcan.gc.ca/n1/pub/62-001-x/2015004/userinfo-usagerinfo-eng.htm) · [2016 schedule](https://www150.statcan.gc.ca/n1/pub/62-001-x/2016011/userinfo-usagerinfo-eng.htm) · [2017 schedule](https://www150.statcan.gc.ca/n1/pub/62-001-x/2016012/userinfo-usagerinfo-eng.htm) · [2018 schedule](https://www150.statcan.gc.ca/n1/release-diffusion/2018-eng.htm) · [2019 schedule](https://www150.statcan.gc.ca/n1/release-diffusion/2019-eng.pdf)

## Replay

From the repository root, use Python 3.11 or later and Poppler's `pdftotext`. Use curl for acquisition. The cache belongs outside the checkout. The offline command reports coverage without printing observation values.

```sh
umask 077
python -B -m studies.fit.cpi.archive --cache /path/to/private-cache --fetch
python -B -m studies.fit.cpi.archive --cache /path/to/private-cache
python -B -m unittest discover -s studies/fit/cpi -v
```

The first command verifies SHA-256 before saving each artifact. The archives can be reused without a network request. The PDF uses a whole-file checksum. The HTML checksums ignore only the CDN’s changing footer script and contact email encoding. The replay checks archive identity, units, month labels, complete quarters and consistency across overlapping releases. The capture uses the Government of Canada weekly checklist as the PDF request referrer so that the archive returns the published document. [Weekly checklist](https://publications.gc.ca/site/eng/weeklyChecklist/issues/2015/15-09-full.html)

`training_levels(cache)` returns floating-point quarterly means by `YYYY-Qn` for 1997Q1–2014Q3. `development_levels(cache)` uses the same format for 2014Q1–2019Q3. `development_quarters(cache)` retains the exact rational means and `available_on` publication dates. Availability has day precision. For a forecast with a time-of-day cutoff, use a conservative end-of-day convention in Toronto time. The 2014 overlap supports transformations with lags and does not extend the common fit beyond 2014Q3.

## Verification and attribution

The verified replay used Python 3.12 and Poppler 26.11.0. A second acquisition of the 58 source files reproduced all quarterly means and development publication dates offline. The downloaded PDF and the publisher’s HTML table agreed for all 217 monthly levels from January 1997 through January 2015. All 18 development months used in the existing C04 comparison matched its frozen publisher digest. Tests reject a changed snapshot, wrong table dates or units, and a substituted all-items row. A quarter with two months is absent.

Adapted from Statistics Canada, *The Consumer Price Index*, January 2015, and *The Daily*, February 26, 2015 through October 16, 2019. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
