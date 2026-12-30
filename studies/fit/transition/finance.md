# Canadian opening working capital

The 1995 Q1 opening uses firms' end-1994 cash relative to an estimate of the preceding year's payroll. The corporate survey measures cash and operating costs for the same enterprises. A separate production account supplies the labour share used to estimate payroll. This opening allocation gives the ten firms 340.791 billion ticks, or 0.524 quarters of modeled payroll, at the inherited opening geometry. Households hold the remaining 734.155 billion ticks of the existing 1,074.946 billion tick deposit stock. The 1995 date labels the opening of a synthetic operating history.

## Observed Canadian balance sheets and flows

The quarterly financial statements use Canadian nonfinancial enterprises in the SIC-C 1980 classification. Cash, receivables, inventory, payables, bank loans and broad borrowings are end-1994 stocks. Four consecutive 1994 quarters supply sales, operating revenue, expenses, earnings and interest. Dividing these flows by four gives a typical quarter. The published *Other operating expenses* component of nonfinancial operating expenses excludes depreciation, depletion and amortization. It still uses accrual accounting. The initial 1995 quarter's matched corporate observations serve as a timing comparison. [Statistics Canada 33-10-0044-01](https://doi.org/10.25318/3310004401-eng) · [Contemporaneous quarterly survey description](https://www150.statcan.gc.ca/n1/daily-quotidien/960524/dq960524-eng.htm)

| Canadian nonfinancial measure | End of 1994 stocks and average 1994 flows | 1995 Q1 stocks and flow |
|---|---:|---:|
| Cash and deposits, CAD billions | 43.078 | 45.529 |
| Operating revenue, CAD billions per quarter | 291.793 | 304.782 |
| Operating expenses excluding depreciation, CAD billions per quarter | 264.825 | 274.291 |
| Operating earnings, CAD billions per quarter | 15.950 | 18.905 |
| Cash in quarters of operating revenue | 0.148 | 0.149 |
| Cash in quarters of operating expenses excluding depreciation | 0.163 | 0.166 |
| Receivables and accrued revenue in quarters of operating revenue | 0.486 | 0.472 |
| Payables and accrued liabilities in quarters of operating revenue | 0.557 | 0.539 |
| Inventory in quarters of operating revenue | 0.445 | 0.445 |
| Bank loans and overdrafts in quarters of sales | 0.274 | 0.269 |
| All reported borrowing in quarters of sales | 1.169 | 1.142 |
| Quarterly operating earnings divided by interest on borrowing | 2.031 | 2.248 |

The separate annual financial and taxation survey gives cash coverage of 0.149 and 0.150 quarters of operating revenue for 1994 and 1995. It gives 1.479 and 1.365 quarters of sales for broad borrowing, above the quarterly survey's 1.169 at end-1994. The opening uses the quarterly survey for every corporate item. The annual measures are an independent coverage comparison. Both archived corporate tables report aggregate operating costs. Neither separates payroll in these years. [Statistics Canada 33-10-0011-01](https://doi.org/10.25318/3310001101-eng) · [1995 annual publication](https://publications.gc.ca/site/eng/9.819553/publication.html)

## Estimate payroll coverage

For each mapped industry, divide the 1994 business-sector labour compensation by labour compensation plus intermediate input costs. Multiply that share by 1994 corporate operating expenses excluding depreciation and divide by four. The result estimates a quarter of corporate payroll. Divide end-1994 corporate cash by this estimate to get quarters of payroll coverage. All three components of the productivity account are in current dollars. Its gross output gives a second scale comparison. Its industry accounts can include the imputed labour income of self-employed workers. They measure production at the industry level, whereas the finance survey uses classified enterprises that can operate across industries. In wholesale and retail, output measures margins and enterprises report gross sales. These differences affect the payroll estimate. [Statistics Canada 36-10-0310-01](https://doi.org/10.25318/3610031001-eng) · [Productivity account methods](https://www150.statcan.gc.ca/n1/pub/13-605-x/13-605-x2007005-eng.htm) · [Input–output valuation](https://www150.statcan.gc.ca/n1/pub/15f0077g/15f0077g2000010-eng.pdf#page=19)

| Model industry | Cash in quarters of corporate sales | Cash in quarters of corporate operating costs excluding depreciation | Productivity account labour share of gross output | Labour share of labour and intermediate costs | Cash in quarters of estimated payroll |
|---|---:|---:|---:|---:|---:|
| Extraction | 0.121 | 0.147 | 8.8% | 14.6% | 1.005 |
| Construction | 0.180 | 0.185 | 32.9% | 35.4% | 0.524 |
| Manufacturing | 0.124 | 0.133 | 20.6% | 23.9% | 0.558 |
| Transportation | 0.239 | 0.257 | 36.5% | 42.7% | 0.602 |
| Other | 0.183 | 0.187 | 39.9% | 49.5% | 0.377 |

The corporate mapping uses petroleum and natural gas for extraction, building materials and construction for construction, and transportation services for transportation. Manufacturing includes eleven groups in beverages, tobacco, wood and paper, chemicals and textiles, metals, machinery and equipment. Other is the published nonfinancial total less the first four groups. Every corporate item reconciles to the national total under this mapping. The corresponding productivity proxies assign crude petroleum, refined products and pipelines to extraction. They place forestry with wood and paper, and food manufacturing and printing with the residual because the finance survey combines those products with retail and broadcasting. The productivity residual includes trade, utilities and other services. It omits the financial and real estate combination and the suppressed education series, while corporate real estate and education remain in the financial residual. The crosswalk is approximate at both the industry and institutional boundaries.

The productivity table publishes two SIC groups named *Other service industries*. Its metadata lists member 52 as the SIC 98 and 99 child of member 49. Member 52's reported 1994 nominal gross output of CAD 298,837.0 million exceeds member 49's CAD 35,963.6 million. Labour compensation and intermediate inputs show the same discrepancy, also present in 1993 and 1995. The calculation uses the published parent group 49 for all three series. [Statistics Canada 36-10-0310-01 and cube metadata](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610031001)

## Carry the basis into the opening ledger

Multiply each industry's payroll coverage by the two model firms' combined opening payroll, valued at the model hourly wage and unit opening productivity. Divide the resulting integer ticks in proportion to each firm's implied payroll. These are pre-invoice cash balances. The ordinary opening procedure reclassifies eligible supplier cash into paired trade claims, including the inherited bank service priority. The amount of cash available to households is the inherited deposit total less aggregate firm cash, split using the inherited household weights.

The prior cash-to-revenue, mixed-population cash-to-payroll and inherited allocation remain controls. The finance adapter also exposes a sector-specific sales-basis comparison in which each firm's share is proportional to its modeled external sales, excluding self-deliveries. Borrowing, bank overdrafts and accrued trade ratios diagnose the opening scale. Their historical amounts include institutions and claims beyond the modeled instruments and have no firm-level distribution here. The existing loan principal, reserves and equity are carried into the opening. Relative to observed corporate expenses, the payroll bridge measures calendar quarters of working liquidity. The operating horizon, trade settlement and credit draw rules determine actual payments.

## Reproduce

Capture outside the repository. The three original public tables are wholly pre-1999, and the parser selects only the stated 1994–95 observations. Reports list the SHA-256 of each source ZIP. An independent capture of the three archives and the resulting JSON report matched byte for byte.

```sh
umask 077
python3 -B -m studies.fit.transition.finance capture "$scratch/finance"
python3 -B -m studies.fit.transition.finance replay "$scratch/finance"
python3 -B -m unittest studies.fit.transition.test_finance -v
```

For integration, `finance.load(folder)` returns the immutable `FinanceBasis`. `finance.basis_dict` and `finance.basis_from_dict` round-trip that basis through JSON. `finance.opening_cash` consumes the basis, quarterly payroll and external sales in model ticks for both firms in each industry, and the inherited deposit total. `finance.summary` reports the actual source quantities, observed ratios and estimated payroll coverage.

Adapted from the Statistics Canada tables linked above. This does not constitute an endorsement by Statistics Canada. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
