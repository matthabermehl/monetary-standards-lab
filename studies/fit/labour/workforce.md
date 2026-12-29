# Canada's working-age population, participation and employment

[Statistics Canada Table 14-10-0287-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410028701) reports national Labour Force Survey estimates. Each input selects Canada, all genders, age 15 and older, and the seasonally adjusted estimate. The national survey estimate uses provincial results. The survey excludes people on reserves and some other groups, including full-time members of the regular Armed Forces and people in institutions. The working-age population here includes people aged 65 and older. Employment counts people. A person with multiple jobs contributes one employed person to this series. [Statistics Canada survey definitions](https://www150.statcan.gc.ca/n1/pub/71-543-g/2015001/part-partie3-eng.htm) and [survey coverage](https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=184485).

| Input key | Table member | WDS vector | Coordinate | Unit |
| --- | --- | ---: | --- | --- |
| `population` | Population | 2062809 | `1.1.1.1.1.1.0.0.0.0` | Thousands of people |
| `participation` | Participation rate | 2062816 | `1.8.1.1.1.1.0.0.0.0` | Labour force as a percent of population |
| `employment` | Employment | 2062811 | `1.3.1.1.1.1.0.0.0.0` | Thousands of employed people |

Each quarter uses the arithmetic mean of three published monthly observations. The participation input averages the published monthly rates. The panel has 285 months and 95 quarters from January 1996 through September 2019 and rejects missing, duplicate, out-of-window, suppressed and incorrectly scaled observations.

## Acquisition and validation

Run from the repository root with Python 3.11 or later. The capture folder is a path outside the repository.

```sh
python3 -B -m studies.fit.labour.workforce ../canadian-inputs/workforce
python3 -B -m studies.fit.labour.workforce ../canadian-inputs/workforce --replay
python3 -B -m unittest studies.fit.labour.test_workforce -v
```

The [WDS](https://www.statcan.gc.ca/en/developers/wds/user-guide) request checks cube metadata and series identity before requesting the fixed date range. The private capture keeps the original responses and stores the request URLs, bodies, retrieval times and SHA-256 hashes in `capture.json`. Offline replay validates the request identities and source checksums before aggregation. A later live capture can produce revised values. Preserve the initial capture to reproduce a run exactly.

The capture used for this study was retrieved 2026-12-29 UTC. The cube revision was dated 2026-12-04. September 2019 observations in the response carry a 2025-01-24 revision timestamp. WDS release timestamps describe published observations in the capture. Their availability in the simulated historical quarter is unverified, even when the model uses a lag. This is a revised-data historical input.

The rendered table returned HTTP 403 for the historical queries. As a cross-check, the [SDMX publisher interface](https://www.statcan.gc.ca/en/developers/sdmx/user-guide) matched 18 monthly values and units from 1996Q1 and 2019Q3. Independently averaging the matched monthly SDMX values reproduced six quarterly means. Run the two cross-check queries with header `Accept: application/vnd.sdmx.genericdata+xml;version=2.1` and compare by vector and reference month.

- [SDMX 1996Q1](https://www150.statcan.gc.ca/t1/wds/sdmx/statcan/rest/data/DF_14100287/1.1+3+8.1.1.1.1?startPeriod=1996-01&endPeriod=1996-03)
- [SDMX 2019Q3](https://www150.statcan.gc.ca/t1/wds/sdmx/statcan/rest/data/DF_14100287/1.1+3+8.1.1.1.1?startPeriod=2019-07&endPeriod=2019-09)

Adapted from Statistics Canada, *Labour force characteristics, monthly, seasonally adjusted and trend-cycle*, January 1996 through September 2019. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence).
