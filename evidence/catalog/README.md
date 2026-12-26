# Canadian evidence source inventory

This inventory records publisher metadata, access and publication boundaries, intended parameter roles and gaps. Statistics Canada Web Data Service (WDS) metadata confirmed 13 table identifiers. The CPI coordinate and policy rate series were checked through their publishers' series metadata endpoints. Other table records identify a candidate cube or publication. Each selected vector, product or survey series still needs its own coverage check.

From the repository root:

```sh
python3 -B tools/plan.py verify A02
python3 -B evidence/catalog/inventory.py
python3 -B evidence/catalog/inventory.py cpi-ca-all
python3 -B evidence/catalog/inventory.py sfs-confidential
```

The first inventory command prints a JSON gap report for the train, development, stress and evaluation windows. It reads the windows from the study protocol. A split within a cube range may still have missing member series, missing observations or unavailable vintages. Unknown coverage stays unknown. For example, the income distribution cube begins in 2020, and the wealth distribution cube begins in 2010. The former has no training coverage, and the latter covers only part of the training window.

The CPI command verifies one published key per month for January 2015 through December 2019. A reference-period request returned exactly 60 rows for Statistics Canada's national all-items vector `41690973`. The capture script discarded the values without writing them to disk or printing them. It checked vector, coordinate, monthly frequency, scale and precision. The separate series metadata and catalogue identify the unit as `index (2002=100)` and the seasonal basis as unadjusted. The verification says nothing about other products, archived vintages or calibration.

## Recheck the publisher metadata

Run the metadata commands from an untracked directory. They contact only metadata endpoints. Live responses may change as publishers revise tables or issue new releases. The response digests in the tracked snapshot identify the bytes used for this audit. The repository carries the selected metadata fields and digests.

```sh
curl --fail --silent --show-error \
  --header 'Content-Type: application/json' \
  --data '[{"productId":18100004}]' \
  'https://www150.statcan.gc.ca/t1/wds/rest/getCubeMetadata' \
  --output cpi-cube.json

curl --fail --silent --show-error \
  --header 'Content-Type: application/json' \
  --data '[{"productId":18100004,"coordinate":"2.2.0.0.0.0.0.0.0.0"}]' \
  'https://www150.statcan.gc.ca/t1/wds/rest/getSeriesInfoFromCubePidCoord' \
  --output cpi-series.json

curl --fail --silent --show-error \
  --header 'Content-Type: application/json' \
  --data '[{"productId":36100104},{"productId":36100431},{"productId":14100287},{"productId":14100063},{"productId":11100065},{"productId":38100235},{"productId":36100660},{"productId":36100662},{"productId":11100223},{"productId":11100066},{"productId":36100478},{"productId":33100270}]' \
  'https://www150.statcan.gc.ca/t1/wds/rest/getCubeMetadata' \
  --output candidate-cubes.json

curl --fail --silent --show-error \
  'https://www.bankofcanada.ca/valet/series/V39079/json' \
  --output policy-rate.json

shasum -a 256 cpi-cube.json cpi-series.json candidate-cubes.json policy-rate.json
```

From the repository root, recheck the development keys with the date-limited endpoint. Use the pipeline as shown so only key metadata reaches the terminal or any redirected file. The snapshot at `cpi-development-keys.json` stores those keys, the request URL, the capture time and the SHA-256 digest of the full response. The source can change on a later retrieval.

```sh
set -o pipefail
curl --fail --silent --show-error --max-time 20 \
  'https://www150.statcan.gc.ca/t1/wds/rest/getDataFromVectorByReferencePeriodRange?vectorIds=41690973&startRefPeriod=2015-01-01&endReferencePeriod=2019-12-31' \
  | python3 -B evidence/catalog/capture_cpi_keys.py
```

Source for the CPI metadata and cube inventory. [Statistics Canada, WDS User Guide](https://www.statcan.gc.ca/en/developers/wds/user-guide) · [Statistics Canada, monthly CPI catalogue and index base](https://www150.statcan.gc.ca/n1/en/catalogue/1810000401)

Source for the policy rate identifier and units. [Bank of Canada, Valet series V39079](https://www.bankofcanada.ca/valet/series/V39079/json)

## Rights and gaps

The project permits public metadata and retrieval instructions from this catalog according to each record's publication policy. A single-source request fails if its artifact is disallowed. Batch reports omit records that disallow the requested artifact. Restricted records can return access instructions only when their policy permits it. The tool validates recorded provenance and expected units before emitting eligible records. A malformed eligible record stops the entire report. Observation export is outside this tool's scope. Statistics Canada aggregate tables and standard public-use microdata may be used subject to attribution, the rest of the Statistics Canada Open Licence and any excluded third-party material. Confidential Survey of Financial Security microdata require authorized access and provider disclosure review. Its command returns access instructions only. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence) · [Public-use microdata licence FAQ](https://www.statcan.gc.ca/en/terms-conditions/open-licence-faq) · [Access to microdata](https://www.statcan.gc.ca/en/microdata)

Adapted from Statistics Canada, *Consumer Price Index, monthly, not seasonally adjusted*, table 18-10-0004-01, reference periods January 2015 to December 2019. The catalogue metadata for this CPI cube is from the December 14, 2026 release. The other table metadata have release dates in `sources.json` and were retrieved December 26, 2026. This does not constitute an endorsement by Statistics Canada of this product. Use the licence's source notice for any future reproduction or adaptation, including the product name and reference date. Reproduce material accurately and confirm rights for excluded third-party content. [Statistics Canada Open Licence, Acknowledgment of Source](https://www.statcan.gc.ca/en/terms-conditions/open-licence)

Source for the policy rate metadata and lending methodology is the Bank of Canada, consulted December 26, 2026. The catalog selects and renames metadata fields and summarizes the methodology. The Bank of Canada does not endorse this catalog or its use. For reuse, attribute the source, disclose changes, verify accuracy and avoid implying endorsement. Check permission for third-party and licensed content. If Bank website content is used in a paid service or document for sale, tell prospective buyers before distribution or sale where the content came from and that it is available free on the Bank website. Follow Valet request limits. The reporting definitions exclude certain lenders, and collection for some outstanding balance and mortgage categories began in July 2016. [Bank of Canada terms, sections 1–3](https://www.bankofcanada.ca/terms/) · [Bank of Canada lending methodology](https://www.bankofcanada.ca/rates/banking-and-financial-statistics/interest-rates-for-new-and-existing-lending-by-chartered-banks/)

CMHC identifies Equifax Canada as the source of its delinquency workbook published November 27, 2026. CMHC describes the figures as organized by region and fiscal quarter from 2012 to 2026. CMHC revised the 2019–2022 tables after finding differences in how institutions reported mortgage information to Equifax. The publisher says periods before 2019 Q1 were unrevised. Its page gives the overall time span. Individual series coverage, exact quarter endpoints, lender inclusion, denominators and Equifax reuse rights still need verification. [CMHC mortgage delinquency metadata](https://www.cmhc-schl.gc.ca/professionals/housing-markets-data-and-research/housing-data/data-tables/mortgage-and-debt/mortgage-delinquency-rate-canada-provinces-cmas)

The rights inventory awaits independent data steward review. It does not certify calibration, redistribution of outcome rows or access to restricted inputs.
