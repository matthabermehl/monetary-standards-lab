# Canadian observations for the formation run-in

The adapter returns eight dated quarters from 1995 Q1 through 1996 Q4. It uses 1994 Q4 levels solely as the base for the first growth observation. The monthly request ends in December 1996 and the quarterly request ends in 1996 Q4. This is historical initialization from archived and revised observations. Each reference quarter supplies the next transition. The 1996 Q4 inputs produce the 1997 Q1 baseline. Release lags and subsequent revisions limit any interpretation as information available to agents at the time.

| Input | Statistics Canada table | Units and coverage |
|---|---|---|
| GDP, personal consumption and business fixed capital investment | [36-10-0137-01](https://doi.org/10.25318/3610013701-eng) | 1968 SNA definitions, 1986 constant and current CAD millions, seasonally adjusted at annual rates. Business investment includes residential construction. |
| All-items consumer prices | [18-10-0010-01](https://doi.org/10.25318/1810001001-eng) | Monthly, seasonally adjusted, earlier linked CPI series (1992=100). The 1996 basket took effect only in 1998. |
| Employment | [14-10-0287-01](https://doi.org/10.25318/1410028701-eng) | Monthly seasonally adjusted total employment, age 15 or older, in thousands of persons. |
| Hours and hourly compensation | [36-10-0206-01](https://doi.org/10.25318/3610020601-eng) | Quarterly seasonally adjusted business sector indexes (2017 = 100). Compensation includes benefits and imputed labour income for self-employed workers. Statistics Canada first published these quarterly estimates in 2000. |
| Business payroll | [36-10-0149-01](https://doi.org/10.25318/3610014901-eng) | Business sector wages, salaries and supplementary labour income in current CAD millions, seasonally adjusted at annual rates. |
| Corporate liquidity and operating revenue | [33-10-0044-01](https://doi.org/10.25318/3310004401-eng) | Total nonfinancial industries, SIC-C 1980. Cash and deposits, receivables and accrued revenue, and payables and accrued liabilities are balance-sheet stocks in CAD millions. Operating revenue is a quarterly flow in CAD millions. |

Each growth field is the ratio of consecutive levels minus one, as a fraction. CPI and employment first average the three reported monthly levels. Implicit deflators divide current-price levels by the corresponding constant-price levels. Total compensation growth combines changes in hours and hourly compensation multiplicatively. The direct payroll series is separate and its annual-rate level is divided by four to express a quarterly flow.

Cash, receivables and payables ratios use the same-quarter operating revenue for the same nonfinancial companies. Over the eight quarters, their medians are 0.156, 0.462 and 0.534 quarters of revenue, respectively. In 1996 Q4, they are 0.163, 0.459 and 0.540. `cash_to_payroll` divides total nonfinancial company cash and deposits by business-sector payroll. For 1996 Q4 this is CAD 53,477 million divided by CAD 81,469 million, or 0.656 quarters of payroll. The two populations differ. The corporate survey covers domestic activities of non-government corporations and the payroll series covers the SNA business sector. Cash can support uses other than payroll, and accrued amounts can reflect obligations outside the simulated supplier network. These ratios provide scale comparisons for a model whose transaction history creates the individual balances. [Contemporary corporate survey description](https://www150.statcan.gc.ca/n1/daily-quotidien/960524/dq960524-eng.htm)

The archived expenditure observations yield real GDP growth of 0.826% in 1996 Q3 and 0.716% in 1996 Q4, consistent at the reported precision with the contemporaneous 0.8% and 0.7% reports. The comparison covers these two GDP changes. [November 1996 release](https://www150.statcan.gc.ca/n1/daily-quotidien/961129/dq961129-eng.htm), [March 1997 Statistics Canada bulletin](https://www150.statcan.gc.ca/n1/pub/11-002-x/11-002-x1997066-eng.pdf#page=1)

## Reproduce the input

From the repository root with Python 3.11 or later, choose an external directory. Capture requires the network. Replay and the synthetic tests work offline.

```sh
umask 077
python3 -B -m studies.fit.formation.prehistory capture "$scratch/prehistory"
python3 -B -m studies.fit.formation.prehistory replay "$scratch/prehistory"
python3 -B -m unittest studies.fit.formation.test_prehistory -v
```

The capture stores the four original WDS responses and a manifest with request URL, request body, retrieval time and SHA-256 for each response. Both live and offline parsing validate Canada, table and vector identities, definitions, units, precision, reference periods, and complete positive observations. For scripted use, `prehistory.load(folder)` returns the ordered tuple of immutable `Quarter` records. The manifest preserves the revision used by a run when a later capture differs.

Adapted from Statistics Canada tables linked above and retrieved December 30, 2026 UTC. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
