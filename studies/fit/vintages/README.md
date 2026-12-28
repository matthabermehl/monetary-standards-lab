# Canadian real activity at the date of release

The inventory covers 91 quarterly issues of Statistics Canada's *The Daily*, with one archive entry per headline reference quarter. The first issue is June 2, 1997 and the last is November 29, 2019. Earlier issues use the full archived issue PDF. From the third quarter of 2012, the inventory links the dated article and its companion real expenditure table. The archived tables preserve what was published in an issue, including revisions. [First archived issue](https://www150.statcan.gc.ca/n1/daily-quotidien/970602/dq970602-eng.pdf) · [Last archived article](https://www150.statcan.gc.ca/n1/daily-quotidien/191129/dq191129a-eng.htm)

## Measures and coverage

| Output measure | First releases in training | First releases in development | Earlier periods available only as revisions in this archive |
|---|---:|---:|---|
| `real_gdp_growth_qoq` | 72, 1997Q1–2014Q4 | 19, 2015Q1–2019Q3 | None |
| `real_household_consumption_growth_qoq` | 10, 2012Q3–2014Q4 | 19, 2015Q1–2019Q3 | 2011Q2–2012Q2 |
| `real_personal_expenditure_growth_qoq` | 62, 1997Q1–2012Q2 | 0 | None |

The 2019Q4 first release falls outside the release window. The private coverage file shows the missing quarters by measure. These records contain a subset of the revisions that were available at the time. In particular, the quarterly table in the November 2012 issue reflects the change to the new definition. The October 2012 historical revision is a separate release outside this inventory of headline quarterly issues. Exact household-consumption growth before 2012Q3 can therefore be used only at the acquired revision date. The file leaves the initial release date blank for those rows. [October 2012 revision](https://www150.statcan.gc.ca/n1/daily-quotidien/121001/dq121001c-eng.htm)

GDP is the national expenditure-based aggregate at market prices. The older consumption measure includes non-profit institutions serving households and Aboriginal general governments. Statistics Canada separated these sectors from household final consumption expenditure in its 2012 revision. The extractor gives each consumption concept its own measure, so any use of the early series as a proxy requires an explicit model choice. Training on the household-only concept leaves much less coverage. [Statistics Canada 2012 revision analysis](https://www150.statcan.gc.ca/n1/pub/13-605-x/2012002/article/11718-eng.htm)

The volume observations are in millions of constant or chained dollars, seasonally adjusted at annual rates. Early vintages use 1986 and 1992 constant prices. In May 2001 Statistics Canada adopted quarterly chain Fisher volumes for expenditure-based GDP and its components. Subsequent releases in the inventory use 1997, 2002, 2007 and 2012 reference dollars. Each row identifies the native real basis. Aggregate definition changes and vintage-specific seasonal factors can affect growth as well as levels. [Statistics Canada chain Fisher methodology](https://www150.statcan.gc.ca/n1/pub/13-605-x/2003001/concept/fisher/metho/index-eng.htm)

## Offline reconstruction

Run from the repository root. Use Python 3.11 or later and Poppler's `pdftotext` for the older issues. The recorded replay used Python 3.12 and Poppler 26.11.0.

```sh
umask 077
python -B -m unittest studies.fit.vintages.test_daily
python -B -m studies.fit.vintages.daily --cache /path/to/private-cache
```

The cache is outside the checkout. For a new cache, add `--fetch` to acquire missing files from the recorded Statistics Canada URLs at one request per second. The command validates each capture against the recorded byte checksum. For HTML, it also accepts a checksum match after removing only the archive CDN's request-specific footer script. A change to the table fails that check. The private `capture-sha256.json` records actual capture hashes, and the CSV points to the frozen sources by their original hashes. Check the provenance and table contents independently before updating an inventory entry.

The command writes `observations.csv` and `coverage.json` in the private cache. The observation key is `(measure, observed_period, vintage)`. The file keeps the source URL and fingerprint, Canada geography, real units, available date, release kind, status and split role. It preserves source growth and levels used in the calculation. Select an observation for an origin using only records whose `available_at` publication date has passed. Preserve the first estimate as a separate benchmark target. Availability is recorded only to the day in Eastern time. In particular, 2014Q4 is a training reference quarter with an initial availability date of March 3, 2015. A training freeze on March 1, 2015 excludes it. [2014Q4 archived article](https://www150.statcan.gc.ca/n1/daily-quotidien/150303/dq150303a-eng.htm)

- `same_release_volume_ratio` divides the current level by the prior level from the same table and subtracts one. The common annual-rate scaling cancels. The series are never summed or divided across releases.
- `published_quarter_percent` divides the already quarterly percentage change by 100 when the table lacks an adjacent level pair. It retains the published growth precision, typically 0.1 percentage point.
- The parser checks any overlapping published quarterly rate against the level ratio with allowance for the source rounding. A status marker remains unavailable if neither growth nor both levels can be read.

From 2003Q1 through 2011Q4, the key-indicator tables print a second row of growth rates under each level row. The extractor reads only rates under the quarterly columns. The November 2007 footnote calls that row a percentage change. All five adjacent quarterly level ratios for each measure reconcile with the printed rates at published precision, corroborating the column interpretation. [November 30, 2007 archived issue](https://www150.statcan.gc.ca/n1/daily-quotidien/071130/dq071130-eng.pdf)

## Verification and attribution

The frozen inventory produced 910 unique dated records, including 520 from level ratios and 390 from published quarterly percentages. There were 480 checks with both level inputs and a publisher rate. Twelve figures from the 1997Q1, 2001Q1, 2002Q2, 2008Q4, 2012Q3 and 2019Q3 initial releases were rebuilt by hand from the source tables and matched the extractor. These spot checks span the switch to chain Fisher volumes, a release that prints quarter growth without adjacent levels, and the 2012 consumption definition change. The check on the 1997Q1 revision confirmed that its later estimate differs while the initial availability date remains fixed. A second cache with freshly fetched copies of the 1997Q1 PDF and the 2019Q3 HTML table reproduced the cached outputs byte for byte. Archive files, observation values and retrieval logs belong in the private cache.

Adapted from Statistics Canada, *The Daily*, archived quarterly Canadian economic accounts and GDP by income and expenditure releases, June 2, 1997 to November 29, 2019, retrieved December 28, 2026. The project extracts and transforms selected cells. This does not constitute Statistics Canada endorsement of the project. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
