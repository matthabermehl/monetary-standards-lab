# Canadian imports by likely use

The trade model charges households for all goods and services imports. This diagnostic allocates the same settled nominal cash to four categories. It leaves household behaviour, identified buyers, total import payments, prices, GDP and capital formation as simulated. In particular, equipment ticks describe cash allocated to a category. They do not install equipment or finance its purchase.

| Diagnostic category | Proxy | Share of total import cash |
|---|---|---:|
| Household | Goods classified for consumption | 15.65% |
| Equipment | Goods classified as capital goods | 15.09% |
| Intermediate | Goods classified as intermediate inputs | 43.00% |
| Residual | Services, passenger cars and other unclassified goods | 26.26% |

Use the 14 overlapping training years from 2000 through 2013. For each year, multiply the published merchandise end-use shares by the corresponding national-accounts imports of goods. Sum those products and divide by total national-accounts imports of goods and services across the same years. The official merchandise shares are on a customs basis. Applying them to national-accounts goods is a coverage approximation. The classification assigns typical uses to products and cannot identify the purchaser or use of a specific shipment. Some capital items extend beyond equipment, and some household purchases are in the residual. Assign the full rounding difference to the residual. [Statistics Canada merchandise shares, based on table 12-10-0090-01](https://www150.statcan.gc.ca/n1/daily-quotidien/171211/cg-a001-eng.htm) · [Statistics Canada expenditure accounts, table 36-10-0104-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610010401)

In Python, use `allocate(sum(detail.trade.import_cost))` after settlement. The returned mapping contains `household`, `equipment`, `intermediate` and `residual` in integer model ticks. Largest-remainder allocation preserves the total exactly for each quarter. `allocate(total_ticks, all_household=True)` exposes the original classification without any rounding transfer.

## Reproduction

Keep the source files outside the repository. Reference periods for the expenditure data are 2000Q1–2013Q4. The publisher's merchandise chart also displays later years through 2016. The calculation reads observations from 2000–2013 only.

```sh
mkdir -p "$scratch/fiscal-use-inputs"
curl --fail --silent --show-error \
  'https://www150.statcan.gc.ca/n1/daily-quotidien/171211/cg171211a001-eng.csv' \
  -o "$scratch/fiscal-use-inputs/bec-shares.csv"
curl --fail --silent --show-error \
  'https://www150.statcan.gc.ca/t1/wds/rest/getDataFromVectorByReferencePeriodRange?vectorIds=62305779,62305780,62305781&startRefPeriod=2000-01-01&endReferencePeriod=2013-10-01' \
  -o "$scratch/fiscal-use-inputs/imports-nominal.json"
python3 -B -m studies.fit.fiscal.import_use "$scratch/fiscal-use-inputs"
python3 -B -m unittest studies.fit.fiscal.test_import_use -v
```

The national-account vectors represent total imports of goods and services, goods imports and services imports in that order. They use nominal CAD millions at seasonally adjusted annual rates. The annualization and scale cancel in the ratio. Check that goods and services exactly sum to total imports for all 56 quarters. A later retrieval may contain revisions. The December 30, 2026 capture hashes are:

| File | SHA-256 |
|---|---|
| `bec-shares.csv` | `cc12db7cf10debc9dbb5cc534dc55784d535e92ba8badcef7c3e3c38f6220991` |
| `imports-nominal.json` | `a1631761fe8ecb29223852ffa96ff38b643792b92f94ad037c9fb9e072d79024` |

> Adapted from Statistics Canada, tables 12-10-0090-01 and 36-10-0104-01, reference periods 2000 to 2013, accessed December 30, 2026. This does not constitute an endorsement by Statistics Canada of this product.

[Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
