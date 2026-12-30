# Canadian investment asset composition, 1997–2013

The experiment allocates each purchasing industry's investment plans across three kinds of producing activity. We pool the published annual investment flows in constant 2017 Canadian dollars. Non-residential buildings and engineering construction go to construction. Machinery and equipment go to manufacturing. Intellectual property and the publisher's rounding residual go to other activity. Extraction and transportation have zero direct supplier allocations under this rule. Transport equipment belongs to machinery and equipment, while transport infrastructure belongs to engineering construction. The table measures the assets purchased and does not identify the supplying industry. [Statistics Canada Table 36-10-0096-01](https://doi.org/10.25318/3610009601-eng)

| Purchasing industry | Construction proxy | Manufacturing proxy | Other activity proxy |
|---|---:|---:|---:|
| Extraction | 73.76% | 9.95% | 16.29% |
| Construction | 14.43% | 82.13% | 3.44% |
| Manufacturing | 18.09% | 53.06% | 28.85% |
| Transportation and warehousing | 50.44% | 43.47% | 6.09% |
| Other industries | 48.05% | 31.04% | 20.91% |

The extraction row covers conventional oil and gas extraction and non-conventional oil extraction. The other purchaser row subtracts the four named groups from all Canadian industries in each year and asset class. Each row pools amounts before division, so years with more investment carry more weight. The pooled extraction row sums to C$872,324 million. It comprises C$643,447 million in buildings and engineering, C$86,807 million in machinery and equipment, and C$142,070 million in other assets and rounding.

The asset mapping is a model assumption. The published flows can include own-account production, use of imported equipment, installation and professional services. They give no contractor identities, margins, indirect supplier relationships or domestic industry multipliers. Assigning all engineering to construction and all equipment to manufacturing can overstate exposure for those suppliers. The zero direct allocation to transportation does not measure its exposure as a supplier. In this experiment its investment and credit can still respond to expectations, demand and financing.

The 30-vector capture contains 498 numeric observations and 12 unavailable non-conventional building observations in 1997–2008. In each of those years the published total minus engineering, machinery and intellectual property was either zero or −C$1 million, within the rounding bound. The proxy assigns zero to those building entries at published precision. This is an imputation for the allocation, with the publisher's blank values preserved in the capture. If the other asset classes no longer reconcile within C$2 million, the loader rejects the input. All other observations must have valid published values, coverage, scales and status codes.

## Reproduce

Use a fresh directory outside the repository. The command validates the cube and vector metadata before fetching the 1997–2013 levels. Offline replay verifies the request identity, response fingerprints, observation dates and units, and asset reconciliation. It returns the same summary as the live command.

```sh
python3 -B -m studies.fit.network.suppliers /path/to/external/suppliers
python3 -B -m studies.fit.network.suppliers /path/to/external/suppliers --offline
python3 -B -m unittest studies.fit.network.test_suppliers -v
```

The source was retrieved December 30, 2026 at 03:30:55 UTC. The cube is stamped November 17, 2026 and its observations December 13, 2023. The cutoff is by reference period. These are revised historical values, with no evidence of availability to firms at the time. All 498 values, twelve missing entries, 30 coordinates, scales and units matched the corresponding SDMX retrieval. [Statistics Canada SDMX guide](https://www.statcan.gc.ca/en/developers/sdmx/user-guide)

```sh
curl --fail --silent --show-error \
  --header 'Accept: application/vnd.sdmx.genericdata+xml;version=2.1' \
  'https://www150.statcan.gc.ca/t1/wds/sdmx/statcan/rest/data/DF_36100096/1.2.1+9+10+14+15+37.1.1+2+3+4+5?startPeriod=1997&endPeriod=2013'
```

| Response | SHA-256 |
|---|---|
| WDS cube metadata | `8a148aaae26e6667559482421d43f1667d4053fae7bc448dd325fcb23bc35910` |
| WDS vector metadata | `9359cc390ee779d2abce320140abec88d6a7f45c6641bdece11548230b9a88d3` |
| WDS levels | `0cd8349dcd58baa0b6ea76ca919c7c2cf20d48bb4a4431f8d6ae75c2df8df296` |
| SDMX XML | `307d29c02c7b990db7d858434695cc1ac0b56ed06ab1553c7f6b9d514f90c421` |

Adapted from Statistics Canada, Table 36-10-0096-01, retrieved December 30, 2026. Statistics Canada has given no endorsement of this study. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
