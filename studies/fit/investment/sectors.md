# Canadian non-residential investment by industry

Real non-residential investment fell C$64.60 billion from 2014 to 2016. Conventional oil and gas extraction and non-conventional oil extraction accounted for C$41.22 billion, or 63.81% of the decline. Their share fell from 85.33% of the first-year decline to 40.86% in the second. The broader mining, quarrying and oil and gas extraction group accounted for 72.49% over both years. [Statistics Canada Table 36-10-0096-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610009601)

| Annual flow, billions of 2017 CAD | 2014 | 2015 | 2016 | Change, 2014 to 2016 |
| --- | ---: | ---: | ---: | ---: |
| All industries | 369.963 | 336.621 | 305.359 | −64.604 |
| Direct oil and gas extraction | 83.957 | 55.507 | 42.733 | −41.224 |
| Conventional oil and gas extraction | 46.680 | 30.966 | 25.495 | −21.185 |
| Non-conventional oil extraction | 37.277 | 24.541 | 17.238 | −20.039 |
| Mining and quarrying except oil and gas | 12.448 | 11.059 | 10.189 | −2.259 |
| Support for mining and oil and gas | 5.434 | 4.078 | 2.087 | −3.347 |
| Other industries combined, excluding direct oil and gas extraction | 286.006 | 281.114 | 262.626 | −23.380 |

The table uses gross investment flows in constant 2017 Canadian dollars with a common fixed price basis. The two extraction rows sum to direct extraction. Non-conventional oil includes oil sands. The residual labeled other industries includes support activities, non-oil mining and all industries outside the mining group. Support covers a combined industry and its C$3.35 billion decline cannot be assigned exclusively to oil and gas. The fixed-price sums used here avoid adding chained-dollar series. The published mining group differs from the sum of its four rounded components by at most C$1 million in these observations. [Statistics Canada non-conventional oil extraction definition](https://www23.statcan.gc.ca/imdb/p3VD.pl?CLV=6&CPV=211114&CST=01012007&CVD=64784&Function=getVD&MLV=6&TVD=64778)

These are shares of the observed aggregate change. They cannot estimate how the economy would have evolved without the oil shock or identify the cause of other industries' changes. Statistics Canada's contemporaneous sector reports associate the downturn with lower crude oil and natural gas prices and report a further drop in capital spending in 2016, particularly among non-conventional producers. Those releases describe sector-survey capital expenditures. This study uses constant-price flows. [2015 industry release](https://www150.statcan.gc.ca/n1/daily-quotidien/161007/dq161007b-eng.htm) · [2016 industry release](https://www150.statcan.gc.ca/n1/daily-quotidien/171006/dq171006b-eng.htm)

## Source selection and boundaries

All six vectors select Canada, 2017 constant prices, investment and total non-residential assets. Reference years are 1995–2018. The published 36-10-0098-01 all-industries series used in the preceding study matched this table's total exactly for all 24 years. Units below are millions of 2017 CAD, so divide by 1,000 to recover the figures above. [Preceding study's capital source](../labour/capital.md)

| Key | Vector | WDS coordinate |
| --- | ---: | --- |
| `total` | 90970612 | `1.2.1.1.1.0.0.0.0.0` |
| `mining_group` | 90970892 | `1.2.8.1.1.0.0.0.0.0` |
| `conventional` | 90970932 | `1.2.9.1.1.0.0.0.0.0` |
| `nonconventional` | 90970972 | `1.2.10.1.1.0.0.0.0.0` |
| `mining` | 90971012 | `1.2.11.1.1.0.0.0.0.0` |
| `support` | 90971052 | `1.2.12.1.1.0.0.0.0.0` |

The metadata cube reports a November 17, 2026 release. Each observation has the December 13, 2023 revision stamp. Values are revised history with annual reference periods. The capture provides no historical first-availability evidence.

## Reproduce

From the repository root, choose a fresh cache path outside the checkout. Update or replace it explicitly if a later retrieval differs.

```sh
python3 -B -m studies.fit.investment.sectors /path/to/external/sectors
python3 -B -m studies.fit.investment.sectors --offline /path/to/external/sectors
python3 -B -m unittest studies.fit.investment.test_sectors -v
```

The live command checks the metadata and exact series identities before requesting levels. Offline replay validates the request fingerprint and raw response hashes, every date and unit, status flags and precision, and the sector sum. `load(Path(...))` returns the six source series and two derived series called `extraction` and `other`, keyed by four-digit reference year.

All 144 values, series coordinates and unit codes matched a separate SDMX 2.1 XML retrieval from the publisher for the same restricted years. The WDS levels were retrieved December 29, 2026 at 13:36:38 UTC. [Statistics Canada SDMX guide](https://www.statcan.gc.ca/en/developers/sdmx/user-guide)

```sh
curl --fail --silent --show-error \
  --header 'Accept: application/vnd.sdmx.genericdata+xml;version=2.1' \
  'https://www150.statcan.gc.ca/t1/wds/sdmx/statcan/rest/data/DF_36100096/1.2.1+8+9+10+11+12.1.1?startPeriod=1995&endPeriod=2018'
```

| Response | SHA-256 |
| --- | --- |
| WDS cube metadata | `8a148aaae26e6667559482421d43f1667d4053fae7bc448dd325fcb23bc35910` |
| WDS vector metadata | `eb33de90c51c3cccfd0d11fd40c9f17b6c0b68aae73fa636c042a18ea1694130` |
| WDS levels | `0b86895d2f2617d104d4b677b1697913bfac8b0761ce2ad2e776d9132c935fc6` |
| SDMX XML | `8edc353c5b429da14ebb9c19de88629de7972a118158692148896f47bde746e0` |

Adapted from Statistics Canada, Table 36-10-0096-01, retrieved December 29, 2026. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
