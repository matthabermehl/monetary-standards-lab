# Dated Canadian price inputs

Use Canada’s all-items Consumer Price Index, without seasonal adjustment, on the 2002 = 100 basis. A monthly level enters the history on the publication day recorded by Statistics Canada. A quarter needs all three months. Its level is their equally weighted arithmetic mean and its availability date is the latest of their three dates. Treat dates as end of day in Toronto. Use the last reference month required by the forecast and check eligibility against its information date.

The [earlier archive](../cpi/README.md) supplies January 1997 through September 2019. For 1997–2014, the evidence establishes availability by February 26, 2015, the day of the [January 2015 publication](https://www150.statcan.gc.ca/n1/en/catalogue/62-001-X2015001). Those early observations all retain that date. January 2015 onward uses each monthly issue of *The Daily*. The [September 2019 table](https://www150.statcan.gc.ca/n1/daily-quotidien/191016/t001a-eng.htm) illustrates the three index columns.

For the extension, the release calendar identifies a candidate issue. The reader checks the issue date embedded in the table and its backlink to the release. It requires the national unadjusted caption, index base, all-items row and all three month labels. Only the current month's column supplies a new level. The previous month and the same month a year earlier must agree exactly with the preceding archive. An inconsistent overlap stops the replay. An archived page is evidence of what the dated publication currently records. A silent correction made to that page after release could go undetected.

Statistics Canada’s calendars list dates for [2019](https://www150.statcan.gc.ca/n1/release-diffusion/2019-eng.pdf), [2020](https://www150.statcan.gc.ca/n1/release-diffusion/2020-eng.pdf), [2021](https://www150.statcan.gc.ca/n1/release-diffusion/2021-eng.pdf), [2022](https://www150.statcan.gc.ca/n1/release-diffusion/2022-eng.pdf), [2023](https://www150.statcan.gc.ca/n1/release-diffusion/2023-eng.pdf), [2024 and early 2025](https://www150.statcan.gc.ca/n1/release-diffusion/2024-eng.pdf) and [2026](https://www150.statcan.gc.ca/n1/release-diffusion/2026-eng.pdf). The dated tables are the authority for the release days.

## Verified coverage

The extension spans the [October 2019 issue](https://www150.statcan.gc.ca/n1/daily-quotidien/191120/t001a-eng.htm) through [September 2026](https://www150.statcan.gc.ca/n1/daily-quotidien/261019/t001a-eng.htm). All 84 monthly tables had matching publication and modification dates. All 168 comparisons with earlier months agreed. An independent extraction counting back from the two rate columns reproduced the 84 current-month levels. Including the base, the offline reader returned 357 monthly levels and 119 complete quarters through 2026 Q3. That final quarter became available on October 19, 2026.

Three publication details affect extraction. The [August 19, 2020 CPI release](https://www150.statcan.gc.ca/n1/daily-quotidien/200819/t001b-eng.htm) took slot B because slot A covered wholesale sales. The [January 20, 2021 table](https://www150.statcan.gc.ca/n1/daily-quotidien/210120/t001a-eng.htm) omitted the hyphen in “All items”. Beginning with [July 2026](https://www150.statcan.gc.ca/n1/daily-quotidien/260817/t001a-eng.htm), the relative importance column disappeared. The three index columns retained their order, labels and reference base.

## Reproduction

From the repository root use Python 3.11 or later, Poppler’s `pdftotext` and curl. Use the same private folder for the base and extension. Run the first command only if the base is missing. The second command extends the archive through September 2026. Change the endpoint to request a shorter extension. The third command replays offline.

```sh
umask 077
python -B -m studies.fit.cpi.archive --cache /path/to/private/prices --fetch
python -B -m studies.fit.signals.prices --cache /path/to/private/prices --through 2026-09 --fetch
python -B -m studies.fit.signals.prices --cache /path/to/private/prices --through 2026-09
python -B -m unittest studies.fit.signals.test_prices studies.fit.cpi.test_archive -v
```

The extension keeps each validated HTML page and a JSON record with its source URL, reference month and SHA-256 of the exact response. Local replay checks the private record against the expected URL, period and file digest. Keep the original folder intact. A fresh download into a new folder can differ in page markup. Compare the levels and dates between captures. The base has separate checksums in the [CPI study](../cpi/README.md).

`prices.months(folder, last_month)` returns `YYYY-MM` keys and `archive.Month` records with integer tenths of an index point and publication date. `archive.quarter_means` converts those records to exact quarterly values and dates. A WDS update timestamp can refer to later maintenance. When using the dated archive with the forecast capture, the WDS monthly levels must match the archived levels.

Adapted from Statistics Canada, *The Consumer Price Index* and *The Daily*. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
