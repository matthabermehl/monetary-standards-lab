# Canadian household wealth and housing payments by income

These retrospective references compare the bottom three income quintiles with the top two. They use observations through 2019 Q3 and annual reference years through 2018. The sources use different units and ranking rules. The model’s lower and higher groups are structural payroll, borrower and asset-owner groups. They have no measured correspondence to these Canadian quintiles. Use the references to judge magnitudes and direction after a simulation. They are descriptive and supply no calibration targets or evidence of a monetary regime’s causal effect.

## Real estate equity and total net worth

The Distributions of Household Economic Accounts (DHEA) rank households by equivalized disposable income. Assets and liabilities are published at the group level as totals in millions of current Canadian dollars. Real estate equity is real estate assets less mortgage liabilities. The assets include structures and land, including household non-residential property. Net worth equals all assets less all liabilities. Deposits are pooled with other financial assets, including securities, so the table cannot identify an equity-plus-deposits basket. The quarterly cube reports only Q4 values over the 2014 Q4–2019 Q3 request window. The other 15 quarters, including 2019 Q3, are explicitly unavailable in the capture. [Table 36-10-0660-01](https://doi.org/10.25318/3610066001-eng), [wealth methodology, sections 5 and 6](https://www150.statcan.gc.ca/n1/pub/13-604-m/13-604-m2022002-eng.htm).

| Reference | Bottom three equity share | Top two equity share | Bottom three net worth share | Top two net worth share |
| --- | ---: | ---: | ---: | ---: |
| 2014 Q4 | 32.96% | 67.04% | 28.46% | 71.54% |
| 2015 Q4 | 33.34% | 66.66% | 28.56% | 71.44% |
| 2016 Q4 | 33.39% | 66.61% | 28.52% | 71.48% |
| 2017 Q4 | 34.03% | 65.97% | 28.94% | 71.06% |
| 2018 Q4 | 34.22% | 65.78% | 29.13% | 70.87% |

The 2016 Survey of Financial Security (SFS) ranks economic families and unattached people by after-tax income. The survey's separate deposits category includes Treasury bills for 2016. Its real estate includes principal residences and other real estate. The narrower basket adds the published deposits category to real estate less mortgage debt. For each measure, sum the quintile levels for the group and divide by the published Canada total for that measure. The current SFS vintage reports millions of 2023 Canadian dollars. Shares use a common price basis within 2016. The SFS is a separate measurement with different coverage and ranks and is also among the inputs behind the DHEA estimates. [Table 11-10-0057-01](https://doi.org/10.25318/1110005701-eng), [companion Canada totals](https://doi.org/10.25318/1110001601-eng).

| Measure for 2016 | Bottom three share | Top two share |
| --- | ---: | ---: |
| Real estate equity plus published deposits category | 36.29% | 63.71% |
| Real estate equity | 35.77% | 64.23% |
| Published deposits category | 41.65% | 58.35% |
| Total net worth | 30.49% | 69.51% |

The SFS basket is the closer reference for the model's housing and deposits measure. Both sources include real estate beyond the model’s residential stock. The model includes mortgage fund units in the higher group's overall portfolio. The comparison with survey equity and deposits excludes those units. Neither Canadian equity calculation adds a lender claim to the balance sheet of one income group. The comparison also reflects the model's treatment of foreign asset holdings. Small movements in the published estimates should be read with measurement uncertainty, especially for ratios derived from a difference of two survey estimates.

## Household resources after housing payments

The 2017 Survey of Household Spending (SHS) gives mean rent, mortgage payments for owned principal residences and income taxes by before-tax household income quintile. Table 1.1 of the CRTC report gives mean gross income for the same survey and quintiles. Income and taxes use the prior income year. The spending estimates are annualized from the survey's spending reference periods. The result is an illustrative cash-flow comparison using the survey's income and spending conventions. Income includes government transfers and investment income reported by the survey. Rent refers to net tenant costs with exclusions for business use and rooms rented out. It does not cover the economic cost of owner occupation. [Table 11-10-0223-01](https://doi.org/10.25318/1110022301-eng), [2017 SHS user guide, sections 2 and 3](https://www150.statcan.gc.ca/n1/pub/62f0026m/62f0026m2018001-eng.htm), [CRTC Table 1.1](https://publications.gc.ca/collections/collection_2019/crtc/BC9-9-2019-eng.pdf#page=37).

The CRTC publication predates the [revision of 2017 spending weights](https://www150.statcan.gc.ca/n1/pub/62f0026m/62f0026m2021001-eng.htm) from the 2011 Census to the 2016 Census. The resulting ratio mixes vintages and is approximate. We compare it with simulated 2017 payments divided by simulated disposable income in 2016. The broader simulation payment ratio uses contemporaneous income.

Take the equal-weight mean of the published quintile means in each group. Compute after-tax income as mean gross income less mean income taxes. Subtract mean rent for the upper end of the range and mean rent plus the full published mortgage payment for the lower end. Mortgage principal and interest are combined in the survey's mortgage payment category. The interval brackets the residual when mortgage interest is between zero and the reported payment. This is an arithmetic bound on the published means, with no estimate of the interest share or statistical confidence interval. The payment burden is the ratio of the mean full payments to mean after-tax income. [Statistics Canada on combining principal and interest in SHS](https://www23.statcan.gc.ca/imdb-bmdi/document/3508_DLI_D10_T22_V1-eng.pdf#page=12).

| Group | After-tax income | After rent and full mortgage payment | After rent only | Full rent and mortgage payments as share of after-tax income |
| --- | ---: | ---: | ---: | ---: |
| Bottom three | $41,031 | $32,913 | $35,880 | 19.78% |
| Top two | $126,032 | $114,267 | $123,943 | 9.33% |

All dollar amounts are nominal Canadian dollars per household. This comparison provides an income-level and payment-burden reference for one survey year. The model's main income measures are real changes per resident and separately credit rent and lending cash flows to higher-income recipients. The survey snapshot cannot establish those changes or isolate comparable receipts. The reported costs cover rent and principal-residence mortgage payments, with shelter items such as utilities, maintenance and property taxes outside the measure.

## Reproduction and checks

Run from the repository root using private folders outside the checkout. `load(folder)` checks capture fingerprints and returns values without local paths or retrieval times. The WDS requests use fixed vectors and reference ranges. Replay validates the publisher's cube labels and codes, series identities, observation dates, units, flags and the reconciliation of rounded quintile totals with the Canada total. CRTC's five published gross-income inputs are recorded in the code.

```sh
../.venv/bin/python -B -m studies.fit.housing.distribution ../housing-inputs/distribution
../.venv/bin/python -B -m studies.fit.housing.distribution ../housing-recapture/distribution
../.venv/bin/python -B -m studies.fit.housing.distribution ../housing-inputs/distribution --replay
../.venv/bin/python -B -m studies.fit.housing.distribution ../housing-recapture/distribution --replay
../.venv/bin/python -B -m unittest discover -s studies/fit/housing -p test_distribution.py -v
```

The two captures agree on cube and observation bytes. Vector metadata is identical after ordering entries by vector ID. Both offline reports agree. An independent check from raw coordinates reproduces the derived shares and payment bounds. The separately requested DHEA distribution-of-value vectors for 2018 Q4 report net-worth shares of 5.6%, 9.0%, 14.5%, 21.4% and 49.5%, within published rounding of each ratio derived from value levels. The companion SFS table reports the same 2016 Canada deposit, property, mortgage and net-worth totals. The captures use the current publisher vintage of the historical reference periods. They do not reproduce the information vintages available in 2014–19.
