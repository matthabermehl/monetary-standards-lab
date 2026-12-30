# Installed capital by buyer

The formation model divides completed purchases among five categories but carries one installed stock per buyer. This ledger carries each buyer's five installed stocks across quarters. Units are integer model lots. Each cell closes at opening stock less its own wear plus finished installations allocated to the cell. Supplier shipments, requests and approvals retain their existing ledgers. The capital addition counts each delivered buy once, including in-house delivery.

Opening category shares use the formation study's calibrated share of nominal 1997 Q1 Canadian fixed investment as a proxy for the stock composition of each buyer. The same shares give a buyer's installation mix when the run-in or an ablation has no asset intentions. Where intentions exist, the buyer's dated asset weights split its completed installations using the formation model's largest-remainder rule. Governments and non-profits are categories represented in modeled buyers' portfolios. The buyer assignment does not estimate the institutional ownership of Canadian capital.

## Depreciation rates

The Canadian estimate uses [Statistics Canada table 34-10-0163-01](https://doi.org/10.25318/3410016301-eng) at 2017 constant prices, in millions of Canadian dollars. The first available observation, 2009 Q1, supplies the starting stock for the rate estimate. The fit uses 2009 Q2 through 2013 Q4. The table starts in 2009, after the simulated opening. The capture uses a revised data vintage and is bounded by historical reference quarter. It is a pooled calibration for the simulation, not the data available to decision makers in an earlier quarter.

| Formation category | Canadian sector and asset | Quarterly rate | Investment / depreciation / net stock vectors |
| --- | --- | ---: | --- |
| Residential | Business sector, total residential construction | 1.0322% | 103844291 / 103844298 / 103844305 |
| Business structures and equipment | Business sector, total non-residential less intellectual property | 2.9055% | 103844286 / 103844293 / 103844300, less IP vectors below |
| Business intellectual property | Business sector, intellectual property products | 5.3270% | 103844290 / 103844297 / 103844304 |
| Government | Government sector, total assets | 2.7779% | 103844306 / 103844313 / 103844320 |
| NPISH | Non-profit institutions serving households sector, total assets | 1.5967% | 103844327 / 103844334 / 103844341 |

The rate divides total observed depreciation by the sum of prior-quarter net stock plus half of current-quarter investment. Midpoint exposure adapts Statistics Canada's [geometric depreciation practice](https://www150.statcan.gc.ca/n1/pub/71-607-x/71-607-x2021029-eng.htm) to quarterly flows. Each reported model rate is rounded to one millionth. Metadata validation checks geography, sector, asset, stock or flow type, units, basis and frequency. The estimator checks positive net stock and depreciation, nonnegative investment and approximate quarterly stock-flow consistency. The largest absolute discrepancies between stock changes and investment less depreciation are 563, 605, 16, 135 and 10 million CAD in category order. The scale check allows 5% of investment plus depreciation, with a minimum allowance of three million CAD for rounded observations. The simulation ledger balances to the lot. The report compares cumulative growth from 2009 Q1 to 2013 Q4 and shares of the five-category total at the latter close. These training comparisons use the same net stocks as the wear calculation. They cannot independently validate depreciation or measure resale values. Accounting depreciation can reflect obsolescence alongside physical wear.

Each model quarter applies the rate to the opening stock before counting new installations. Within each buyer the expected category losses sum to a single rounded total, with ties to even. The category whole-lot losses use largest remainders in formation category order. This leaves project proposals and aggregate capital accounting with exactly the same per-buyer wear. Inactive buyers' assets still wear down. The renewal ledger only creates replacement and maintenance obligations for active buyers.

The equal-rate control uses the former 2% quarterly rate on all categories. Its buyer total matches the prior rounded wear formula. The two business capital categories also provide a separate stock measure for examining business production capacity. Estimating capital services would require defensible utilization and relative service weights across categories. The table's rates describe depreciation of value and can reflect obsolescence alongside physical deterioration.

## Reproduction

Run from this checkout. The first command uses the retained capture outside the repository. A new bounded capture uses the same entry point with a new folder and the offline flag omitted.

```sh
../.venv/bin/python -B -m studies.fit.transition.capital --offline ../transition-inputs/capital
../.venv/bin/python -B -m unittest -v studies.fit.transition.test_capital
```

The rate array was `[10322, 29055, 53270, 27779, 15967]`. The independent recapture produced identical metadata and observation responses. `capital.load(folder)` returns the rates as a tuple. A study can persist this tuple as a JSON array and reconstruct it with `tuple(array)` before passing it to `depreciation(stocks, rates=...)`.
