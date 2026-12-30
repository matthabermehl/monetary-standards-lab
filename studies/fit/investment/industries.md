# Canadian investment outside mining and extraction

The annual decline in Canadian non-residential investment outside mining, quarrying and oil and gas extraction widened from C$2.148 billion in 2015 to C$15.625 billion in 2016. Transportation and warehousing and manufacturing accounted for C$8.010 billion, or 51.3%, of the 2016 decline outside that group. In 2015, investment gains outside the group offset C$6.740 billion of C$8.885 billion in gross declines, before C$3 million of rounding. In 2016, only information and cultural industries and educational services posted gains. Together they offset C$1.036 billion of C$16.661 billion in gross declines. [Statistics Canada Table 36-10-0096-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610009601)

| Annual change, billions of 2017 CAD | 2014 to 2015 | 2015 to 2016 |
| --- | ---: | ---: |
| All industries | −33.342 | −31.262 |
| Mining, quarrying and oil and gas extraction | −31.194 | −15.637 |
| All other industries combined | −2.148 | −15.625 |
| Transportation and warehousing | +2.139 | −4.050 |
| Manufacturing | −0.882 | −3.960 |
| Finance, insurance, real estate, rental and leasing | +0.762 | −1.826 |
| Utilities | −1.357 | −1.302 |
| Government sector | +1.881 | −0.832 |
| Construction | −0.900 | −0.631 |
| Accommodation and food services | +0.067 | −0.590 |
| Administrative and support, waste management and remediation | −0.996 | −0.541 |
| Agriculture, forestry, fishing and hunting | −1.240 | −0.512 |
| Health care and social assistance | +0.632 | −0.506 |
| Professional, scientific and technical services | −0.604 | −0.483 |
| Wholesale trade | −1.332 | −0.400 |
| Non-profit institutions serving households | −0.442 | −0.386 |
| Retail trade | −0.988 | −0.365 |
| Other services except public administration | −0.071 | −0.225 |
| Arts, entertainment and recreation | +0.411 | −0.052 |
| Educational services | −0.073 | +0.181 |
| Information and cultural industries | +0.848 | +0.855 |
| Change in published total less sum of industry levels | −0.003 | 0.000 |

The published government sector aggregates government activities. Adding a separate public administration row to these groups would overlap the publisher's partition. The investment measure covers non-residential assets only, including the changes reported for the finance and real estate group. These are changes by industry of investment. The data alone cannot distinguish spillovers from oil and gas investment from independent changes in demand, project timing or other causes. The [extraction decomposition](sectors.md) shows the group components separately.

## Reproduce

Run from the repository root and use a fresh cache path outside the checkout.

```sh
python3 -B -m studies.fit.investment.industries /path/to/external/industries
python3 -B -m studies.fit.investment.industries --offline /path/to/external/industries
python3 -B -m unittest studies.fit.investment.test_industries -v
```

The provider checks that the 19 included groups exhaust the direct children of the table's national all-industry total and validates the coordinates and labels in [the source specification](industries.py) before requesting observations. It captures exactly 2014, 2015 and 2016 for each group and the total under the same fixed 2017 price basis. `load(Path(...))` returns levels in millions of CAD for those years and an explicit signed `rounding_residual`. The three level residuals were C$3 million, zero and zero. The preceding sector capture gives the same national and mining group totals for all three years.

The reference capture was retrieved at 13:40:57 UTC on December 29, 2026. The cube release stamp is November 17, 2026 and all observations carry the December 13, 2023 revision stamp. These are revised levels with annual reference dates. All 60 values, coordinates and units matched an independent SDMX XML response for the same vectors and dates. [Statistics Canada SDMX guide](https://www.statcan.gc.ca/en/developers/sdmx/user-guide)

```sh
curl --fail --silent --show-error \
  --header 'Accept: application/vnd.sdmx.genericdata+xml;version=2.1' \
  'https://www150.statcan.gc.ca/t1/wds/sdmx/statcan/rest/data/DF_36100096/1.2.1+2+8+13+14+15+35+36+37+38+39+43+44+45+46+47+48+49+50+56.1.1?startPeriod=2014&endPeriod=2016'
```

| Response | SHA-256 |
| --- | --- |
| WDS cube metadata | `8a148aaae26e6667559482421d43f1667d4053fae7bc448dd325fcb23bc35910` |
| WDS vector metadata | `4e48c88706e7905df554764919cb824a4064251d0d7d803d0d61b20e72b0159b` |
| WDS levels | `311c0c8ed92316393518a28dd7a818cf9b25f2762ea7556ffd949978f50f1073` |
| SDMX XML | `ebe315da40b3a061a3fd630d8ad454884dd5cedeb27b177ecdca18017080f776` |

Adapted from Statistics Canada, Table 36-10-0096-01, retrieved December 29, 2026. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
