# Canadian annual business-sector productivity

The source is Statistics Canada, [Table 36-10-0208-01](https://doi.org/10.25318/3610020801-eng), 1994–2018 observations from the April 7, 2025 release. The three annual indices are in publisher units with 2017 = 100. The business sector excludes public administration, non-profit institutions and the imputed rental services of owner-occupied dwellings. All computations, use and interpretation are the study authors’ responsibility. See the [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence).

| Loader key | Publisher measure | Vector | Coordinate |
|---|---|---:|---|
| `mfp` | Multifactor productivity | 41712881 | 1.1.1.0.0.0.0.0.0.0 |
| `labour_input` | Labour input | 41712949 | 1.5.1.0.0.0.0.0.0.0 |
| `capital_services` | Capital input | 41713051 | 1.11.1.0.0.0.0.0.0.0 |

Multifactor productivity divides real business-sector GDP by combined labour and capital inputs. It is a growth-accounting residual and inherits the GDP numerator. Labour input weights hours by hourly compensation across worker categories. Capital input measures the flow of capital services with rental-price weights. The latter two series differ from unweighted hours and the year-end stock of installed assets. See the [publisher’s concepts and definitions](https://www150.statcan.gc.ca/n1/pub/71-607-x/71-607-x2021011-eng.htm).

These are revised annual historical observations. The April 2025 timestamps identify the release served during capture. First-publication dates and readings are unavailable in this capture. A lag moves the observation period back while the revision risk remains. Annual values cover the full reference year. An in-year simulation can use earlier whole-year readings in a retrospective sensitivity with this distinction recorded. The annual provider preserves the original years, levels and raw point flags without interpolation.

## Reproduce

From the repository root, choose a new directory outside the checkout. Keep the responses outside Git.

```sh
python3 -B -m studies.fit.labour.mfp /path/to/new/private/cache
python3 -B -m unittest studies.fit.labour.test_mfp -v
```

`mfp.load(Path(...))` replays the same cache without network access. It verifies the metadata requests, response hashes, vector identities, publication flags and exact period coverage. The 1994 opening observation supports lagged differences early in the simulation.

The [WDS capture](https://www.statcan.gc.ca/en/developers/wds/user-guide) ran on 2026-12-29 UTC. Its manifest records the request body, URL, retrieval timestamp and SHA-256 for each exact response.

| Response | SHA-256 |
|---|---|
| Cube metadata | `3e8bd26900387a3c167eea3cb0fe92030a62fca0cde414e41f3c7790e5ed686c` |
| Series metadata | `88badd11ab79c863bd1b3fe8ff0b24503865181061777fe606ee239f6c707ffa` |
| Annual levels | `1c201d6cdfea35c1a66bbf7850321e2a4d0aa5adeaddcc145d51833bf43f9a58` |

A separate [SDMX data request](https://www150.statcan.gc.ca/t1/wds/sdmx/statcan/rest/data/DF_36100208/1.1+5+11.1?startPeriod=1994&endPeriod=2018) matched each WDS index level by vector and year for all 75 annual observations. The rendered table request returned HTTP 403. The comparison verifies agreement between two Statistics Canada delivery formats of the same revised data. A live re-download can change after a publisher revision.
