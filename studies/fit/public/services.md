# Government production and fiscal programs

This module models four public employers and a consolidated government. Federal services, provincial and territorial services including health, education, and municipal and other local services have separate payroll, operating purchases, service hours, and fixed capital. Education covers government service providers across orders of government. The local classification includes municipal and Indigenous government services in the source. Health is grouped with the provinces for the simulation.

## Opening basis

The Canadian anchors below are retrospective 1997 training measures. They initialize one model economy. Later quarters use the planned inputs and the settlement ledger.

| Opening measure | Anchor |
| --- | ---: |
| Government share of economy jobs | 18.73% |
| Government share of economy hours | 17.38% |
| Government employee compensation / nominal GDP | 12.30% |
| Government final consumption / nominal GDP | 19.85% |
| Consumption of fixed capital / nominal GDP | 2.76% |
| Model operating procurement / nominal GDP | 4.79% |
| Government fixed investment / nominal GDP | 2.90% |
| Employment insurance payments / nominal GDP | 1.20% |
| Old age security, CPP and QPP benefits / nominal GDP | 4.90% |
| Federal child and family benefits / nominal GDP | 0.59% |

The opening procurement proxy is final consumption less gross compensation and consumption of fixed capital. This residual can include other national-accounts adjustments. The wage share of compensation is 83.08%, a proxy from the public administration industry with narrower coverage than government services. Gross employer benefits are modeled as a funded payroll expense. The aggregate transfers in the table are selected household programs. Other household transfers, non-household transfers and public enterprise production are outside these program lines. [Statistics Canada labour accounts](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610048001) · [Statistics Canada expenditure GDP](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610010401) · [Statistics Canada government accounts](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610047701)

| Public portfolio | Share of government jobs | Share of government hours | Share of compensation | Illustrative assets | Preparation time | Service life |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| Federal | 12.36% | 14.72% | 16.44% | Federal facilities | 8 quarters | 25 years |
| Provincial | 40.25% | 38.96% | 35.04% | Hospitals and provincial facilities | 12 quarters | 35 years |
| Education | 32.34% | 30.98% | 33.29% | Schools and campuses | 10 quarters | 40 years |
| Municipal | 15.05% | 15.34% | 15.23% | Local water, streets and facilities | 8 quarters | 35 years |

The industry allocations for procurement (18%, 42%, 27%, 13%) and investment and depreciation (15%, 38%, 30%, 17%) are modeling assumptions, as are asset mixes, service lives and preparation times. OAS denotes the source's elderly-benefits line. The child and family anchor uses the applicable historical federal benefits, including the child tax benefit. [Statistics Canada labour accounts](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610048001) · [Statistics Canada government accounts](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610047701) · [Public Accounts of Canada 1997–98](https://publications.gc.ca/collections/Collection/F1-25-1998E.pdf#page=16)

## Quarterly decisions and clearing

`opening` takes total normalized labour hours and, optionally, separately normalized jobs. The economy's nominal benchmark equals `gdp_lots × price`. By default, each sector's physical opening stock equals benchmark quarterly depreciation lots times its illustrative life in quarters. A caller moving an existing stock from another production ledger supplies `capital_stock_lots`. This preserves the exact transferred quantity and derives consumption of fixed capital from it. The opening pipeline represents cohorts already in preparation, one opening-sized cohort due each quarter of the lead time.

`plan` indexes each sector's planned staffing to population. The gap between comparable dated total and market labour measures limits sector hours and, where supplied, jobs. Gross wages and benefits scale with funded hours and the public offer, indexed to the exogenous-to-government business wage quote. Intermediate consumption per staffed hour stays at its opening rate. The hours-to-jobs ratio is stable within each sector before resource constraints and integer rounding. Jobs and hours are model units with the caller's opening normalization.

The EI amount indexes the opening benefit to population and wage. A one-percentage-point decrease in lagged business activity increases the EI multiplier by five percentage points, with a 50% floor and 300% ceiling. Pensions and child benefits follow population and the price quote. These are aggregate response assumptions. The model does not include eligibility histories, ages, household composition, or statutory benefit schedules.

The market payroll levy is 32% at opening. Its rate moves by one basis point per four basis points of lagged business activity change, bounded at 30–36%. A separate levy applies 25% to any supplied dated nonlabour taxable income. The caller supplies the measurable taxable base and settles collections. Employer benefits are included in compensation. Employee withholding is 20% of funded gross public wages and flows directly back to the consolidated government, so only employee take-home pay leaves the government account. These are compact fiscal mechanisms with effective rates chosen for this model economy.

Capital budgets index opening investment to population and add one-quarter of the extra opening physical stock implied by positive population growth. Baseline investments represent replacement and net capacity growth in the opening mix. Each portfolio uses its own fixed approval-to-delivery lag. This rule requires no return hurdle, oil price, collateral appraisal, or business credit. Mature cohorts can execute partly because they are bundles of divisible lots. Unfilled due lots roll to the next quarter. Public fixed capital forms on settlement of the matured delivery. Preparation consumes calendar time with no separately modeled construction work in progress or interim cash releases. Only physically delivered capital enters stock on top of carried stock after wear.

`close` applies the authorized external cash and actual goods constraints to payroll, cash benefits, operating purchases, then matured capital cohorts, in that order. When a line is constrained, sector shares are scaled by their requested amounts, subject to integer settlement. `planned.spending_ticks` is the net maximum cash requirement at planning-stage goods availability. `spending_ticks` is actual net cash paid and `gross_spending_ticks` adds public employee withholding. Unpaid household entitlements are reported as a contemporaneous shortfall. The model keeps a deferred capital pipeline with `capital_requested_lots` (new requests), `capital_due_lots`, `capital_lots` (execution), and `deferred_capital_lots`.

The integrated run adds a broad collection equal to 13% of prior resident goods spending in domestic lots at the prior quote, less a quarter of carried government cash, bounded between zero and 20% of current market payroll. This is collected through payroll. It proxies omitted tax bases and is an assumed effective collection rule. The sensitivity uses 19%. Employee benefits flow directly to household deposits as a simplification. Actual net outlays deduct withheld pay. The 25% nonlabour levy applies to the prior dividend up to the unlocked high household balance.

In a separate budget sensitivity, scheduled project deliveries and operating purchases share the remaining goods budget proportionally after payroll and transfers. Only the current scheduled cohort receives that priority. Overdue lots can fill from any additional capacity. All due capital is distributed across jurisdictions in proportion to claims. Neither rule guarantees resources or borrows outside the auction.

## Production and expenditure measures

Each sector's funded hours produce a nonmarket service at its own opening cost per hour, in opening-price-equivalent lots. `service_lots` rounds that amount for reporting, whereas `service_volume` preserves the precise fractional volume for the Fisher calculation. The current service deflator follows the ratio of gross compensation to that volume and uses the indexed wage offer when service is zero. This input-based volume measures activity supplied. It assumes invariant quality and productivity per funded hour.

Nominal public gross value added equals compensation plus consumption of fixed capital at the current goods quote. Nominal government consumption is public gross value added plus market operating procurement. The model includes public value added alongside market production and includes government consumption on the expenditure side. Procurement and investment already draw on market output, and both require physical goods and a matching payment. Cash benefits change household income and spending power. Wear enters the production account and stock ledger without an appropriation or corresponding goods sale.

Run the focused tests from the workspace with `python3 -B -m unittest studies.fit.public.test_services -v`. Tests cover the opening shares and transferred stock, funded hours and job limits, payroll and transfer settlement, goods scarcity, fractional public service, and preparation and deferral through the quarter when a new capital cohort matures.
