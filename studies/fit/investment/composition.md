# Where non-residential investment fell in 2015 and 2016

Real Canadian non-residential investment fell from C$369.963 billion in 2014 to C$336.621 billion in 2015 and C$305.359 billion in 2016, at constant 2017 prices. The annual declines were 9.01% and 9.29%. This measures aggregate investment. The earlier comparison per employed person also includes changes in employment. [Statistics Canada Table 36-10-0098-01](https://doi.org/10.25318/3610009801-eng)

## Geographic changes

| Location | 2014–15 change (C$bn) | 2015–16 change (C$bn) | 2014–16 change (C$bn) | Share of national net decline |
|---|---:|---:|---:|---:|
| Canada | −33.342 | −31.262 | −64.604 | 100.00% |
| Alberta | −28.746 | −18.742 | −47.488 | 73.51% |
| Saskatchewan | −3.773 | −2.867 | −6.640 | 10.28% |
| British Columbia | −4.247 | −0.714 | −4.961 | 7.68% |
| Quebec | −1.563 | −2.891 | −4.454 | 6.89% |
| Ontario | +4.920 | −7.116 | −2.196 | 3.40% |
| Newfoundland and Labrador | −0.096 | +1.789 | +1.693 | −2.62% |
| Remaining provinces and territories | +0.177 | −0.731 | −0.554 | 0.86% |
| National less regional changes | −0.014 | +0.010 | −0.004 | <0.01% |

Alberta's share of the annual decline decreased from 86.22% in 2015 to 59.95% in 2016. Ontario accounted for 22.76% of the second year's net drop after offsetting part of the decline in 2015. Newfoundland and Labrador offset part of the decline in 2016. Each share divides the signed local change by the signed national change. A positive local change yields a negative share when the country contracts. All ten provinces and three territories appear in the machine-readable breakdown. The separately published historical grouping of the Northwest Territories including Nunavut overlaps the two separate territories and is excluded.

The published national level exceeds the sum of the provincial and territorial figures by C$238 million, C$224 million and C$234 million in 2014, 2015 and 2016. This is larger than independent rounding to millions could explain. The source slice leaves its cause unresolved, and the breakdown retains the difference explicitly without assigning it to a region. A [separate price-basis check](https://www150.statcan.gc.ca/t1/wds/sdmx/statcan/rest/data/DF_36100096/1+2+3+4+5+6+7+8+9+10+11+12+14+15.1+2.1.1.1?startPeriod=2014&endPeriod=2018) found gaps no larger than C$2 million at current prices in 2014–18 and at constant prices in the 2017 base year. This is consistent with differences in how deflated aggregates are constructed. The gap contributes −C$4 million to the C$64.604 billion national change.

## National asset changes

| Asset | 2014–15 change (C$bn) | 2015–16 change (C$bn) | 2014–16 change (C$bn) | Share of national net decline |
|---|---:|---:|---:|---:|
| Engineering construction | −21.439 | −12.947 | −34.386 | 53.23% |
| Machinery and equipment | −8.625 | −11.466 | −20.091 | 31.10% |
| Intellectual property products | −4.840 | −1.684 | −6.524 | 10.10% |
| Non-residential buildings | +1.563 | −5.165 | −3.602 | 5.58% |
| National less asset changes | −0.001 | 0.000 | −0.001 | <0.01% |

The four top-level asset groups reconcile to the national total within C$1 million. The table uses constant-price estimates, and the provincial and asset changes describe the same national decline from different perspectives. Their contributions cannot be added across tables. Engineering construction spans multiple industries. A contemporaneous Statistics Canada survey also reported depressed oil and gas investment in Alberta in 2016. That survey measures spending on tangible assets at current prices and serves as separate context. The two composition tables locate the decline geographically and by asset type and leave the causal contribution of oil prices unresolved. [Statistics Canada Capital and Repair Expenditures Survey, February 2017](https://www150.statcan.gc.ca/n1/daily-quotidien/170228/dq170228c-eng.htm)

## Reproduce

The loader selects annual investment flows in millions of constant 2017 CAD. It validates metadata before requesting the fixed 2014–16 slice. Coordinates select Canada and each province and territory for all non-residential assets, and Canada alone for the four distinct top-level asset categories. All records cover all industries. The national series is vector v91658324 and matches the three corresponding levels in the prior capital capture. The [provider](composition.py) lists the exact vectors for the remaining 17 series.

```sh
python3 -B -m studies.fit.investment.composition /path/to/private/cache
python3 -B -m studies.fit.investment.composition /path/to/private/cache --offline
python3 -B -m unittest studies.fit.investment.test_composition -v
```

Use a fresh external directory for the live capture. `capture.json` records the three request identities, retrieval times, response hashes, the cube release stamp and publisher observation revision stamps. The December 29, 2026 UTC capture reports a November 17, 2026 cube release. Each observation uses the December 13, 2023 revision. WDS level response SHA-256 is `b424f5e941bb5cccfaf38c9d669497b621e0c56fe6926fc65dbd7ba5b6b0ac0d`. The cache captures revised levels and supplies only a retrospective decomposition.

All 54 observations matched the corresponding Statistics Canada SDMX results. The cross-check paired coordinates, vectors and years, and checked dollars, scale and reporting precision. Use `Accept: application/vnd.sdmx.genericdata+xml;version=2.1` for these date-bounded queries. [SDMX geography data](https://www150.statcan.gc.ca/t1/wds/sdmx/statcan/rest/data/DF_36100098/1+2+3+4+5+6+7+8+9+10+11+12+14+15.2.1.1.1?startPeriod=2014&endPeriod=2016) · [SDMX national asset data](https://www150.statcan.gc.ca/t1/wds/sdmx/statcan/rest/data/DF_36100098/1.2.1.1.2+3+4+16?startPeriod=2014&endPeriod=2016)

Adapted from Statistics Canada, Table 36-10-0098-01, retrieved December 29, 2026 UTC. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
