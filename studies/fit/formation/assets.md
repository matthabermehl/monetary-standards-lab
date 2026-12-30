# Asset demand

The continuity study split every installation using the same five 1997 Q1 spending shares. Here, buyers form separate intentions for residential structures, business nonresidential structures and equipment, business intellectual property, general government and nonprofit institutions serving households (NPISH). Their intentions change expansion proposals before loan assessment and ordering. Their shares of those intentions determine how delivered installations are recorded. The same decisions, physical capital, prices and settlement rules apply to fiat, Bitcoin and the fixed-stock twin. [Continuity investment coverage](../continuity/assets.md)

## Canadian training observations

Statistics Canada provides quarterly Canadian investment and demand measures at seasonally adjusted annual rates. Opening weights use only current-price investment in 1997 Q1. The five amounts sum to the published broad measure within the allowance for rounding to millions of dollars. The model normalizes by the sum of the five amounts. The training targets use each published chained 2017 CAD component separately. The regressions never add chained amounts. [Quarterly expenditure accounts](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610010401) · [Fisher volume indexes](https://www150.statcan.gc.ca/n1/pub/13-606-g/2016001/article/14622-eng.pdf#page=14)

| Category | Opening share | Real investment vector | Training driver vector | Last closed simulator quarter |
|---|---:|---:|---|---|
| Residential | 24.255% | 62305734 | 62305724, real household consumption | Real household purchases |
| Business nonresidential structures and equipment | 51.782% | 62305735 | 62305752, real GDP | Fisher real GDP |
| Business intellectual property | 8.543% | 62305738 | 62295553, corporate net operating surplus | Common-good value of production less payroll, expressed in lots |
| Government | 14.746% | 62305740 | 62305731, real government consumption | Public purchases in lots |
| NPISH | 0.675% | 62305739 | 62295550, wages and salaries | Payroll in common-good lots |

Divide Canadian nominal surplus and wages by the implicit GDP deflator from vectors 62305783 and 62305752. In the simulator, dividing payroll by the common-good quote converts it into lots. The operating-margin proxy uses gross production and payroll. It omits the items in the national accounts that distinguish gross production margins from corporate net operating surplus. The NPISH wage driver proxies households' capacity to support nonprofits. The model has no separately funded government or NPISH investment account, mortgage decision or research inventory. [Quarterly income accounts](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610010301)

For each asset, regress its quarterly log investment growth less quarterly log real GDP growth on the preceding quarter's log growth in its driver, with an intercept. The subtraction measures relative growth because the inherited expansion plan already tracks aggregate supply growth. Sixty-six input/target pairs use driver changes from 1997 Q2 through 2013 Q3 and asset changes from 1997 Q3 through 2013 Q4. Slopes are in log points of relative investment growth per log point of driver growth. The intercept is recorded through the target mean and the signal is centered at the training driver mean. Thus the adjustment measures the response to a signal away from typical growth and does not add the average relative trend each quarter.

| Category | Slope | In-sample R² |
|---|---:|---:|
| Residential | +0.625 | 0.018 |
| Business nonresidential structures and equipment | +1.551 | 0.130 |
| Business intellectual property | +0.158 | 0.144 |
| Government | +0.493 | 0.017 |
| NPISH | −3.381 | 0.055 |

These are descriptive fits in revised historical observations. Housing, government and NPISH have weak statistical fits. The negative NPISH estimate records a countercyclical association in this specification. It gives no estimate of how wages cause nonprofit investment. The coefficients are frozen for all simulated dates and arms. Later simulations use their own ledger and do not read subsequent Canadian investment or driver observations. Comparisons with broad gross fixed capital formation and the narrower Canadian nonresidential investment measure use the inherited reporting sources and remain outside these regressions. [Existing comparison and its coverage](../continuity/assets.md#retrospective-development-observations)

## From a closed quarter to an order

Compare two adjacent closed quarters. Approximate four quarters of excess investment growth by multiplying the centered one-quarter response by four and exponentiate it. Bound the driver by its observed training range and the component factor by 0.8 and 1.2. When a proxy drops to or rises from zero, use the corresponding end of the input range. A proxy at zero for both periods gives no impulse. The first order uses neutral factors only when there is no prior quarter. With a run-in it uses the last two settled quarters. Available opening payroll is implied by the production recipe until an actual posting exists.

To form a buyer's intentions, multiply each opening mix weight by its component factor raised to the buyer's industry exposure. Both firms in an industry share the fixed exposures below. These are assumptions about which intended uses most directly reach each modeled buyer. The opening mix stays identical across industries.

| Buyer industry | Residential | Business structures and equipment | Business IP | Government | NPISH |
|---|---:|---:|---:|---:|---:|
| Extraction | 0.5 | 1.5 | 1.0 | 0.5 | 0.5 |
| Construction | 1.5 | 1.0 | 0.5 | 1.5 | 0.5 |
| Manufacturing | 0.5 | 1.5 | 1.0 | 0.5 | 0.5 |
| Transportation | 0.5 | 1.5 | 1.0 | 1.0 | 0.5 |
| Other | 1.0 | 0.5 | 1.5 | 1.0 | 1.5 |

The sum of the five intentions scales only the positive part of the fresh 25% expansion term. The adjusted proposal enters the next planning round with the usual 75% weight. See the [project calculation](projects.md). Replacement needs and financial and delivery limits are decided by the common simulation. Split each buyer's actual installations using the normalized intentions and integer largest remainders. This conserves all delivered lots. A buyer with no delivery records zero in each category. The allocations describe intended use of one common installed good, so category totals support composition comparisons without implying separate physical stocks or category-specific prices.

## Reproduce

Run from the repository root. The live capture requests opening observations for 1997 Q1 and training observations from 1997 Q1 through 2013 Q4 in two separate bounded calls. The verifier checks table and vector identity, member labels, frequency, unit, published precision, observation status, reference windows and raw-file fingerprints. The capture manifest records original request parameters, retrieval timestamps and response SHA-256 values. Both tables report the publisher's November 30, 2026 release in the December 30, 2026 UTC capture. These are revised values for pre-2014 reference periods. The synthetic tests exercise the lag, independent inputs, initial conditions, integer allocations, zero quantities and deliberate input corruption.

```sh
umask 077
python3 -B -m studies.fit.formation.assets /path/to/external/assets
python3 -B -m studies.fit.formation.assets /path/to/external/assets --offline
python3 -B -m unittest studies.fit.formation.test_assets -v
```

Adapted from Statistics Canada under its [Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence). This does not constitute endorsement by Statistics Canada.
