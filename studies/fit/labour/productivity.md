# Canadian business-sector productivity, hours and jobs

The three series are national, quarterly, seasonally adjusted indices with 2017 = 100. The capture covers 1994 Q1 through 2019 Q3 inclusive. The earlier observations support lagged growth calculations before the 1997 model opening. The last reference period accepted is July 2019, the first month of the third quarter. [Statistics Canada table 36-10-0206-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610020601) and [measurement guide](https://www150.statcan.gc.ca/n1/pub/13-605-x/2024001/article/00003-eng.htm).

| Loader key | Vector | Coordinate prefix | Definition |
| --- | --- | --- | --- |
| `productivity` | 1409153 | 1.1.1 | Real business-sector GDP per hour worked |
| `hours` | 1409155 | 1.1.3 | Hours worked across all jobs within the same business-sector boundary |
| `jobs` | 1409157 | 1.1.5 | Employee, self-employment and unpaid family jobs within the same business-sector boundary |

The job index counts jobs and can include a person's second job. Labour Force Survey employment counts people. The business sector excludes general government and certain nonprofit and household production. The three index levels have an arbitrary common base and their levels cannot be read as quantities of output, hours or workers. Matched index ratios permit growth computations. Dividing the hours index by the jobs index gives an index of hours per job up to a normalization. Using all three series as independent growth channels would double count labour. Labour productivity and hours combine to recover business-sector output growth up to index reporting precision. Their contemporaneous combination is unsuitable as an independent GDP forecasting input.

## Acquisition and checks

From the repository root, with Python 3.11 or later and curl:

```sh
python3 -B -m studies.fit.labour.productivity /path/outside/repository/productivity
python3 -B -m studies.fit.labour.productivity /path/outside/repository/productivity --check
python3 -B -m unittest studies.fit.labour.test_productivity -v
```

The first command resolves table and vector metadata, then retrieves the fixed [vector reference-period range](https://www.statcan.gc.ca/en/developers/wds/user-guide). The other commands run offline. The capture manifest contains the request URL and body, SHA-256 of each raw response and retrieval time in UTC. The WDS responses preserve reference dates, precision, scale, observation status and publisher revision dates. Reacquisition can change the values and the hashes. Store the raw responses and manifest outside Git for exact replay.

The 2026-12-29 UTC capture contains 103 observations per series. The table timestamp is 2026-12-03 08:30 local and the three historical slices carry observation revision stamps of 2026-06-03 08:30 local. Statistics Canada began publishing these quarterly series in December 2000 with backfilled history. Treat the captured rows as revised history throughout. Neither a lag nor an older observation date restores an original release or supplies an as-of predictor.

All 309 unique historical cells from the WDS slice agreed with the corresponding [filtered publisher CSV](https://www150.statcan.gc.ca/t1/tbl1/en/dtl!downloadDbLoadingData-nonTraduit.action?pid=3610020601&latestN=&startDate=19940101&endDate=20190701&csvLocale=en&selectedMembers=%5B%5B1%5D%2C%5B1%5D%2C%5B1%2C3%2C5%5D%5D) by vector, geography, sector and reference quarter. The CSV reported an index with 2017 = 100, scalar units and three decimal places. Two quarter-on-quarter growth checks reconstructed independently from the CSV follow. Both use percent, without annualization.

| Quarter | Productivity | Hours | Jobs |
| --- | ---: | ---: | ---: |
| 1997 Q1 | 1.3855 | 0.2043 | 1.0142 |
| 2019 Q3 | 1.1132 | -0.9578 | -0.3327 |

Adapted from Statistics Canada, table 36-10-0206-01, 1994 Q1 through 2019 Q3, retrieved December 29, 2026 UTC. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence).
