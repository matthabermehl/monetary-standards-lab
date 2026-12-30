# Canadian non-residential investment by industry, 1995–2018

The input is annual gross non-residential investment at constant 2017 Canadian dollars, reported in millions. Use it for opening investment shares, pre-event calibration, and comparisons with the 2015–16 decline. It is a revised historical snapshot. The reference year marks the activity period. It does not establish when those values were available to firms or researchers. [Statistics Canada Table 36-10-0096-01](https://doi.org/10.25318/3610009601-eng)

| Model group | Source |
| --- | --- |
| Extraction | Conventional oil and gas plus non-conventional oil extraction, vectors 90970932 and 90970972 |
| Construction | Construction, vector 90971132 |
| Manufacturing | Manufacturing, vector 90971172 |
| Transportation | Transportation and warehousing, vector 90972052 |
| Other | Total all industries, vector 90970612, less the four named groups |

The mining, quarrying and oil and gas extraction vector 90970892 checks that direct extraction is within its parent. Other includes mining and quarrying outside direct extraction, support activities for mining and oil and gas, and all remaining industries. It also includes any rounding residual from using the reported national total. Industry refers to who undertakes the investment. Construction as an industry is distinct from engineering construction as an asset type. The provider verifies the cube hierarchy, series labels, coordinates, units, precision and status before supplying values. It requests exactly the seven vectors and covers 24 annual observations per vector. The check against the earlier national capital capture matched all 24 totals. Both the direct extraction series and the three named group series matched their corresponding earlier captures for every overlapping year. [Earlier extraction breakdown](../investment/sectors.md) · [Earlier industry breakdown](../investment/industries.md) · [Capital benchmark](../labour/capital.md)

Investment by transportation and warehousing rose C$2.139 billion from 2014 to 2015, then fell C$4.050 billion from 2015 to 2016. Manufacturing fell C$0.882 billion in the first year and C$3.960 billion in the second. The changes measure annual industry flows. They cannot identify suppliers' exposures to oil, the timing of project cancellations within the year, firm-level credit restrictions or causal spillovers.

## Reproduce

Choose a new archive directory outside the checkout. The module captures the original WDS responses and records URL, request body, retrieval time and SHA-256 fingerprints. The offline command checks those fingerprints and repeats the same validation. `load(Path(...))` returns five groups, each mapping four-digit reference-year strings to dollar values in millions.

```sh
python3 -B -m studies.fit.network.history /path/to/private/history
python3 -B -m studies.fit.network.history /path/to/private/history --offline
python3 -B -m unittest studies.fit.network.test_history -v
```

The captured level records carry the publisher release stamp `2023-12-13T08:30`. A separate SDMX retrieval matched all 168 observations, including vector identities, coordinates, unit codes, scale and precision. [Statistics Canada SDMX guide](https://www.statcan.gc.ca/en/developers/sdmx/user-guide)

```sh
curl --fail --silent --show-error \
  --header 'Accept: application/vnd.sdmx.genericdata+xml;version=2.1' \
  'https://www150.statcan.gc.ca/t1/wds/sdmx/statcan/rest/data/DF_36100096/1.2.1+8+9+10+14+15+37.1.1?startPeriod=1995&endPeriod=2018'
```

| Response | SHA-256 |
| --- | --- |
| WDS cube metadata | `8a148aaae26e6667559482421d43f1667d4053fae7bc448dd325fcb23bc35910` |
| WDS vector metadata | `0130f5528e92a088ad98d6f607d6c513017797c624a4ef8015c46d111a8f5d0e` |
| WDS levels | `e8a45cb399502584f161081e75540ff10eb0d48426b09369848e69cfec35029c` |
| SDMX XML | `9f4023ad17619b03c0b45b70531c5437bd7015d191e91d13f43b7fc5c2e3d5f2` |

Adapted from Statistics Canada, Table 36-10-0096-01, retrieved December 30, 2026 UTC. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
