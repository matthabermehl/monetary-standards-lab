# Canadian investment coverage

Statistics Canada table 36-10-0104-01 gives a consistent 1997 Q1 current-price split of Canadian gross fixed capital formation (GFCF). Business residential structures, business nonresidential structures and equipment, and business intellectual property sum to published business GFCF. Business, general government and non-profit institutions serving households (NPISH) sum to published broad GFCF. Government and NPISH retain their full fixed-investment totals across asset types. The residential measure refers to business residential structures and the business split follows Canadian national accounts coverage, including investment in owner-occupied housing. [Quarterly expenditure accounts](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610010401&request_locale=en) · [Canadian System of Macroeconomic Accounts, chapter 5](https://www150.statcan.gc.ca/n1/pub/13-606-g/13-606-g2016001-eng.pdf#page=130)

## 1997 Q1 opening composition

The domestic basket denominator is household consumption plus general-government consumption plus broad GFCF, as in the earlier renewal measurement. The selected series give CAD 850,232 million at annual rates for this basket and CAD 891,748 million for GDP. The published final domestic demand aggregate also includes NPISH consumption, yielding CAD 861,476 million. All three denominators use the same quarter, adjustment and current-price basis. [Renewal measurement](../renewal/measurement.md)

| Expenditure | Share of domestic basket | Share of GDP | Share of broad GFCF |
| --- | ---: | ---: | ---: |
| Business residential structures | 5.018% | 4.785% | 24.255% |
| Business nonresidential structures, machinery and equipment | 10.714% | 10.215% | 51.782% |
| Business intellectual property products | 1.768% | 1.685% | 8.543% |
| General government fixed investment | 3.051% | 2.909% | 14.746% |
| NPISH fixed investment | 0.140% | 0.133% | 0.675% |
| Business nonresidential including intellectual property | 12.481% | 11.900% | 60.324% |
| Broad GFCF | 20.690% | 19.727% | 100.000% |

The earlier November 2014 vintage put broad GFCF at 20.812% of its domestic basket and 19.858% of GDP. This opening composition comes from revised historical flows in the same reference quarter. Treat any opening capital stock allocation based on this revised flow composition as a model assumption.

## Retrospective development observations

The quarterly GFCF volume vectors cover 2014 Q1 through 2018 Q4. For the 2014–16 comparison, divide each quarterly seasonally adjusted annual rate by four and sum over the four quarters of the year, equivalently their mean. Do this within each published series. Average the four contemporaneous quarterly observations of total Canadian employment from the labour study, using a common denominator for every series. The predecessor used an annual all-industry nonresidential investment series measured at constant 2017 prices. It covers a different population and uses a different price calculation from the expenditure-account volume series. The table includes separate within-series growth comparisons. [Labour Force Survey input](../labour/workforce.md) · [Prior annual capital input](../labour/capital.md)

| Measure | 2014 annual real CAD billions | 2015 | 2016 | Per-worker growth, 2015 | Per-worker growth, 2016 | Per-worker growth, 2014–16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Broad GFCF | 520.168 | 493.068 | 470.125 | −5.877% | −5.272% | −10.839% |
| Business GFCF | 439.935 | 411.918 | 389.849 | −7.027% | −5.972% | −12.580% |
| Business residential structures | 149.879 | 155.641 | 161.755 | +3.114% | +3.253% | +6.469% |
| Business nonresidential structures, machinery and equipment | 245.885 | 218.001 | 191.287 | −11.964% | −12.824% | −23.253% |
| Business intellectual property products | 42.166 | 37.325 | 36.677 | −12.104% | −2.374% | −14.190% |
| General government fixed investment | 76.958 | 78.130 | 78.017 | +0.808% | −0.792% | +0.010% |
| NPISH fixed investment | 3.376 | 3.072 | 2.259 | −9.652% | −26.953% | −34.003% |
| Prior all-industry nonresidential capital investment | 369.963 | 336.621 | 305.359 | −9.653% | −9.876% | −18.575% |

The expenditure table publishes real business total including residential, real nonresidential structures and equipment, and real intellectual property separately. A real business nonresidential aggregate including intellectual property would require a separately published series or a documented chain-index calculation. Adding or subtracting published chained volumes to construct it confounds changes in quantities and their weights. The older all-industry series is a useful diagnostic for investment scope, under its own all-industry and asset coverage. [Fisher volume indexes in the Canadian national accounts](https://www150.statcan.gc.ca/n1/pub/13-606-g/2016001/article/14622-eng.pdf#page=14)

## Capture and replay

Run from the repository root with a fresh external cache. The two scopes have separate request manifests and observation files. The opening-only loader reads opening inputs even when the development capture is absent. The development observations are retrospective comparison inputs.

```sh
python3 -B -m studies.fit.continuity.assets /path/to/external/assets
python3 -B -m studies.fit.continuity.assets /path/to/external/assets --offline --scope opening
python3 -B -m studies.fit.continuity.assets /path/to/external/assets --offline --scope development
python3 -B -m unittest studies.fit.continuity.test_assets -v
```

`opening_summary(load_opening(capture))` returns nominal amounts, fractions of the closed basket and GDP, and component weights as fractions of broad GFCF. The five ledger keys are `residential`, `business_structures_equipment`, `business_ip`, `government` and `npish`. `load_development(capture)` returns published chained millions at annual rates by series and `YYYYQ#`, including published `broad` and `business` aggregates. Pass `load(capture)` plus the existing labour providers' `employment` and `investment` series to `annual_comparison` to reproduce the three-year comparison. The per-worker levels use CAD rather than thousands of CAD.

| WDS member | Opening current-price vector | Development chained-dollar vector |
| --- | ---: | ---: |
| Broad GFCF | 62305763 | 62305732 |
| Business GFCF | 62305764 | 62305733 |
| Business residential structures | 62305765 | 62305734 |
| Business nonresidential structures, machinery and equipment | 62305766 | 62305735 |
| Business intellectual property products | 62305769 | 62305738 |
| NPISH GFCF | 62305770 | 62305739 |
| General government GFCF | 62305771 | 62305740 |
| Household consumption | 62305755 | |
| NPISH consumption | 62305761 | |
| General government consumption | 62305762 | |
| GDP at market prices | 62305783 | |
| Final domestic demand | 62305784 | |

The December 30, 2026 capture used a November 30, 2026 cube. Each opening and development value had the November 29, 2024 revision stamp. Separate Statistics Canada SDMX queries for the same narrow windows matched all 12 opening and 140 development levels. WDS metadata, request parameters, status, dates, units and response fingerprints are validated on replay. [Web Data Service guide](https://www.statcan.gc.ca/en/developers/wds/user-guide) · [SDMX guide](https://www.statcan.gc.ca/en/developers/sdmx/user-guide)

```sh
curl --fail --silent --show-error \
  --header 'Accept: application/vnd.sdmx.genericdata+xml;version=2.1' \
  'https://www150.statcan.gc.ca/t1/wds/sdmx/statcan/rest/data/DF_36100104/1.2.1.2+8+9+10+11+12+13+16+17+18+30+31?startPeriod=1997-Q1&endPeriod=1997-Q1'
curl --fail --silent --show-error \
  --header 'Accept: application/vnd.sdmx.genericdata+xml;version=2.1' \
  'https://www150.statcan.gc.ca/t1/wds/sdmx/statcan/rest/data/DF_36100104/1.1.1.10+11+12+13+16+17+18?startPeriod=2014-Q1&endPeriod=2018-Q4'
```

| Captured response | SHA-256 |
| --- | --- |
| WDS cube metadata, both scopes | `7fecc27723e12b87a3dae7a9342dea29eb60d89ec371fb66ffa908c8a91e3833` |
| WDS opening vector metadata | `c7556680ee0d2f09429162b3746a18fddfdd6f8598f47cb0954281955a14b4d4` |
| WDS opening levels | `c14e6e8aa329a30ff66fcfe4249347c7794d6084497e0717cba23aed58f648a8` |
| WDS development vector metadata | `bc0f871cb0de5ff8621e698a77a410279d5041c7c05106b36863a12e657a7e42` |
| WDS development levels | `a61487207d0c8afd0d43547c2e2982db1d8fc447526d1b5503d4927c089a2f76` |
| SDMX opening values | `60ffb36d1c8141b60416e3a3d0021b8d4189d01167b4fba4b90afa4171c0e9ec` |
| SDMX development values | `185417506736909d231bb45c0aa5e4c1153c636116318ecf741d50c066cff1a1` |

Adapted from Statistics Canada, Table 36-10-0104-01, retrieved December 30, 2026. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
