# Canadian corporate finance

Statistics Canada’s [Table 33-10-0007-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3310000701) reports quarterly corporate balance sheets and income statements. The nonfinancial total excludes management of companies and enterprises. See the [2019 Q3 coverage note](https://www150.statcan.gc.ca/n1/daily-quotidien/191126/dq191126a-eng.htm) on government-controlled and nonprofit corporations. All data are revised industry aggregates. The metadata retained here does not establish seasonal adjustment.

`finance.load` verifies request identities, response hashes, dates, literal definitions, units, quality and completeness. The 40 series cover 1999 Q1–2019 Q3 with 3,320 observations in millions of current Canadian dollars. We did not collect 1997–98. The training summary uses 1999–2013. Full calendar years end in 2018.

Extraction includes support activities (NAICS 211 and 213). It covers more businesses than the oil and gas investment series. Construction, manufacturing and transportation also have their own profiles. The remaining industry uses the overlapping nonfinancial total as a proxy. The data provide no within-industry size or risk distribution.

Use year-end balance sheets and the sum of four quarterly flows of operating revenue, operating profit and interest expense. Negative earnings are retained and zero denominators yield a missing ratio.

| Output | Definition |
|---|---|
| `cash_to_revenue` | Cash and deposits / operating revenue |
| `borrowings_to_revenue` | Borrowings / operating revenue |
| `interest_coverage` | Operating profit or loss / interest expense on borrowing |
| `borrowings_to_equity` | Borrowings / total equity |
| `liabilities_to_assets` | Total liabilities / total assets |
| `operating_margin` | Operating profit or loss / operating revenue |


Borrowings exclude the separate affiliate account category. Liabilities include non-debt obligations. Interest expense covers borrowing and excludes principal. The annual training median is taken across 15 aggregate ratios per industry. A missing annual ratio leaves its training mean and median undefined. The model identifies any missing ratio it requires before scaling the stocks. Multiplying stock-to-annual-sales ratios by four gives a target relative to an average quarter of sales. Using these targets at the 1997 opening is retrospective.

The source reports classification changes in 2010, IFRS/ASPE changes in 2011 and a lease standard change in January 2019. We retain the breaks and [publisher quality codes](https://www150.statcan.gc.ca/t1/wds/rest/getCodeSets). Assets less liabilities and equity differ from zero in 130 of 415 industry quarters. In 30 the discrepancy exceeds C$1 million, reaching C$5 million. The cause is unknown. The adapter preserves each residual. An initial one-million threshold failed on the published figures.

## Reproduction

```sh
../.venv/bin/python -B -m unittest studies.fit.adaptive.test_finance -v
../.venv/bin/python -B -m studies.fit.adaptive.finance ../adaptive-inputs/finance
../.venv/bin/python -B -m studies.fit.adaptive.finance ../adaptive-inputs/finance --offline
```


Use a new capture directory outside Git. The [tests](test_finance.py) cover year boundaries, negative profits, missing denominators, future observations and changes to definitions, units, status or bytes. Statistics Canada data are covered by the [Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence).
