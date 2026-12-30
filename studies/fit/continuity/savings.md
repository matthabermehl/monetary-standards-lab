# Canadian personal deposits and household purchase authority

Bank of Canada series in Statistics Canada table 10-10-0109-01 report Canadian chartered-bank personal deposits in millions of Canadian dollars. The three unadjusted categories add exactly to the separately published personal total in all 202 captured months. The study uses the observation for the last month of each quarter. The source reports monthly averages for this period and an IFRS reporting change during 2011. This is a revised historical capture with reference periods ending in December 2013. [Statistics Canada 10-10-0109-01](https://doi.org/10.25318/1010010901-eng) · [Bank of Canada 2013 E1 bulletin, p. 52](https://www.bankofcanada.ca/wp-content/uploads/2013/07/bfs_july2013.pdf#page=52) · [Bank of Canada E1 series and notes](https://www.bankofcanada.ca/rates/banking-and-financial-statistics/selected-monetary-aggregates-and-their-components-formerly-e1/)

| Personal deposit category | Vector | Minimum share | Median share | Maximum share | Dec. 2013, C$ million |
| --- | ---: | ---: | ---: | ---: | ---: |
| Chequable | 41552775 | 20.69% | 25.45% | 29.38% | 218,362 |
| Non-chequable notice | 36818 | 11.02% | 17.67% | 32.13% | 253,139 |
| Term | 36823 | 40.15% | 56.63% | 65.84% | 316,243 |
| Total | 41552774 | | | | 787,744 |

Divide each stock by same-quarter nominal household final consumption expenditure (v62700456) at seasonally adjusted quarterly rates. Across 1997 Q1–2013 Q4, the median is 0.624 quarters of expenditure for chequable, 1.055 for chequable plus notice, 1.421 for term and 2.443 for the personal total. The 68 quarterly ratios are computed from levels before taking medians. The scale compares bank-sector deposit stocks to national accounts expenditure, which includes imputed consumption. The source distinguishes fixed-term from non-chequable notice balances but provides no early withdrawal terms or maturity distribution. In the diagnostic, funds represented by the notice category stay eligible for purchase to reserve the restriction for a conservative subset of term-like balances. [Statistics Canada 36-10-0124-01](https://doi.org/10.25318/3610012401-eng) · [Renewal household liquidity input](../renewal/household.md)

## Mapping to the model

At the frozen renewal opening, modeled household deposits are 1.361 quarters of modeled household purchases, compared with 2.443 for historical personal deposits. Assigning the full 56.63% term share would leave 43.37% of modeled household deposits eligible for purchases. For the diagnostic, apply the share as a cap and protect 1.055 quarters of spending for each household bucket where funds permit. With the low and high spending anchors of 18% and 40% of nominal potential, respectively, the rule initially restricts 39.88% of low and 10.94% of high balances, or 22.51% in aggregate. A floor based on chequable deposits alone would restrict 51.05% in aggregate. The floor governs reclassification and is separate from the existing chequable spending target. There is no estimated distribution of restricted deposits across the modeled households.

For a household with total deposits `D` and reference quarterly spending `S`, the limit for newly classifying deposits into term savings is based on a target of `min(floor(0.566307 × D), max(0, D − ceil(1.054546 × S)))`, with full-precision calibration values used in code. The floor limits new locks from that household's own deposits. If the existing stock of restricted savings exceeds the target, it matures on its original schedule. All monetary state is in integer ticks and the same rule applies to F, B and K.

1. At opening, the target amount moves into four buckets with dues in the next four quarters. Differences of floored cumulative allocations distribute every tick across those buckets.
2. At the start of a quarter, the due bucket becomes liquid. Wages and current bank distributions, less tax, change liquid purchase authority. The release changes availability within the existing deposit and contributes zero income.
3. Purchases settle from this authority. Firm dividends arrive at close. At most `max(0, current net income − purchases) + dividends` can enter a new four-quarter restriction, subject to remaining room below the target. Existing restricted principal and released liquidity do not replenish the restriction by themselves.
4. Closing total deposits equal opening deposits plus net income and dividends less purchases. Term classification and maturity preserve total deposits and leave aggregate funding unchanged. Four quarters is a diagnostic scheduling assumption. The rule adds no term interest or withdrawal charges.

## Reproduce

Run from the checkout root with a new path outside Git for a live capture. The capture stores raw publisher JSON, exact request parameters, UTC retrieval times and SHA-256 checksums. The CLI replay checks these before reading data. The rule in the report is the JSON object accepted by `SavingsRule`.

```sh
../.venv/bin/python -B -m studies.fit.continuity.savings ../continuity-inputs/savings
../.venv/bin/python -B -m studies.fit.continuity.savings ../continuity-inputs/savings --offline
../.venv/bin/python -B -m unittest studies.fit.continuity.test_savings studies.fit.renewal.test_household -v
```

Adapted from Statistics Canada, captured December 30, 2026 UTC. This does not constitute an endorsement by Statistics Canada. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence) · [Web Data Service](https://www.statcan.gc.ca/en/developers/wds/user-guide)
