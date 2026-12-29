# Canadian non-residential capital and investment

Both series cover Canada, all industries and total non-residential fixed assets. Each level is in millions of constant 2017 Canadian dollars. The capture uses the national aggregate provided by Statistics Canada, with no aggregation across assets or provinces. Table 36-10-0098-01 gives comparable coverage and units for the annual flow and year-end stock. [Statistics Canada Table 36-10-0098-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610009801)

| Loader key | Measure | Vector | WDS coordinate | Time basis |
| --- | --- | --- | --- | --- |
| `stock` | Geometric end-year net stock | `v91658457` | `1.2.1.8.1.0.0.0.0.0` | End of calendar year |
| `investment` | Investment | `v91658324` | `1.2.1.1.1.0.0.0.0.0` | Sum over calendar year |

These are aggregate real stock and flow measures. They exclude residential capital and have broader industry coverage than business-sector labour productivity. The stock is depreciated capital, distinct from a capital-services index. Dividing the levels by same-year average employment in thousands and multiplying by 1,000 gives constant 2017 CAD per employed person. The flow per worker retains an annual time basis.

## Capture and replay

Run from the repository root with Python 3.11 or later and curl. Choose a fresh private directory outside the repository for the live capture. Replay checks the raw response hashes, series definitions, units, status flags and all 24 years for each vector. The licence permits reuse with attribution. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)

```sh
python3 -B -m studies.fit.labour.capital /path/to/private/capital
python3 -B -m studies.fit.labour.capital --offline /path/to/private/capital
python3 -B -m unittest studies.fit.labour.test_capital -v
```

The capture stores the exact request bodies, URLs and UTC retrieval times. The API calls first validate the table and vector metadata, then request an inclusive range from January 1, 1995, through January 1, 2018. Annual reference timestamps mark the start of the year identified by the observation. They carry no information about when the value first became available. The range omits the year containing 2019 Q4 and all later years. [Web Data Service guide](https://www.statcan.gc.ca/en/developers/wds/user-guide)

The December 29, 2026 capture has cube release time November 17, 2026, at 08:30 publisher time. WDS reports December 13, 2023, at 08:30 for every captured point. These are revised historical values. The original calendar-year 2018 capital release was November 19, 2019, outside the development window ending in 2019 Q3. A reference-period lag using revised values is suitable for conditional replay, with release and revision risk disclosed. A real-time historical replay would require the vintages actually available at each model origin. [Statistics Canada 2018 capital release](https://www150.statcan.gc.ca/n1/daily-quotidien/191119/dq191119b-eng.pdf)

| Response | SHA-256 for the reference capture |
| --- | --- |
| Cube metadata | `d92c86da98b4f029a13c352d0ad0ebff2f5bee99b6e878ccc6b1a7a3349367c2` |
| Vector metadata | `fd30f2719392e70495f29e97c2c1120eea2216e281fa71447c57fbc6a12589f0` |
| WDS levels | `a3e120a01fc130dec4cdc7a819448688d706978ebc2ee8dbee9f57e704e3cb69` |
| SDMX 2.1 XML cross-check | `95e9600b13fd44b366c3b985dc70f99b7dd2447f633d32c6292fa1d2166fab66` |

All 48 values, vector identities, and unit codes matched a separate SDMX 2.1 XML retrieval. The cross-check requested the same two coordinates and date bounds. The date-filtered rendered table returned HTTP 403, so the cross-check used the two publisher APIs. [Statistics Canada SDMX user guide](https://www.statcan.gc.ca/en/developers/sdmx/user-guide)

```sh
curl --fail --silent --show-error \
  --header 'Accept: application/vnd.sdmx.genericdata+xml;version=2.1' \
  'https://www150.statcan.gc.ca/t1/wds/sdmx/statcan/rest/data/DF_36100098/1.2.1.1+8.1?startPeriod=1995&endPeriod=2018'
```
