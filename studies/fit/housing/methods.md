# Reproducing the Canadian housing study

The [research plan](../../../docs/exec-plans/completed/canada-housing.md) sets out the proposed changes. Previously observed Canadian outcomes motivated these experiments. They are retrospective, including the later comparisons. No evaluation score, monetary ranking or welfare conclusion follows.

## What happens to a dollar or a bitcoin?

All cases share the settlement rules within a given experiment. The [transition model](../transition/methods.md) supplies the ten establishments, shipment links, loan books, wage and price updating, income groups, estate sales and 1995–96 operating history. At the first quarter of 1997 both systems inherit the same real and financial balances. Fiat permits issuer advances and uses a policy rate. Bitcoin and a neutral fixed-base control have the same fixed settlement stock and lending rules. The default annual anchors are +2% and −2%, respectively. They affect initial beliefs and subsequent learning. The pressure signal uses bank loans relative to reserves. It does not measure the remaining bitcoin supply.

1. **Assign the opening claims.** Split each buyer's five capital accounts by use. Half the completed dwelling lots, rounded down, back the inherited lower-group loan. Assign remaining title to the higher group. Scale the opening structure quote with the [1997 land-to-dwelling ratio](../transition/household.md). The land quantity stays fixed as development changes density. Earmark one eighth of the higher group's unlocked deposits each for domestic and overseas investors, and one fiftieth for an outside education buyer. These are assumed initial ownership shares of existing money. Neither department of the outside sector creates purchasing power.
2. **Produce and finance.** Use current labour and efficiency for production. [Business capital](production.md) affects operating capacity. Tangible business capital alone backs establishment loans and estate sales. Institutional assets provide separate government and nonprofit capacity indices. Actual institutional service use remains unobserved. Housing raises measured output through construction and occupancy. Do not also value it as productive plant or count land appreciation as production. Each project faces its own category's replacement costs, demand and return test. All buyers still source a common physical production lot.
3. **Protect liquidity.** Borrowers first reserve senior bank service, then collect the preceding quarter's supplier claims. The inherited rule defers a quarter of eligible invoice payments. The new amount set aside before dividends is the larger of upcoming debt service and the industry's opening cash-to-payroll ratio times planned payroll at the current wage cost. It is a target for withholding payouts. It cannot supply cash to a short buyer. Reopening a failed business protects earmarked funds and one month of the previous quarter's resident purchases, including imports and excluding exports.
4. **Settle shelter and loans.** The lower group needs three fifths of occupied lots and rents the positive difference from its owned lots. Cash rent uses opening quotes and unlocked deposits after payroll and tax. Record any shortfall without creating a rent claim. Allocate collected investor rent at opening ownership. The [mortgage fund](mortgage.md) services principal and interest. The interest rate resets to the current annual rate plus 1.5 points, with a zero floor. Once every four quarters one twelfth of the rented quantity seeks ownership. At most an eighth of after-tax payroll remaining after paid rent goes to the down payment. The underwriting limits also use that net payroll. A cash-out refinance can draw on equity when no purchase settles. This does not model switching lenders or negotiating a fixed term.
5. **Trade existing titles.** Domestic and foreign investors can retain money or buy and sell completed lots against the higher group's residual ownership. The [portfolio rule](portfolio.md) uses lagged regional price trends, expected inflation, rental yields, nominal rates and a preference for property. A sale redistributes existing deposits and title. Foreign balances are excluded from resident wealth. Operating cash, investment loans and the bank's settlement stock stay separate from investor money. All flows use one unit of account. The economy has no exchange market or second production system.
6. **Spend and export.** Use a trailing geometric mean of up to four quarterly hours-times-efficiency growth factors in the carried-forward part of the household order. Current payroll, cash and tax still affect demand. Interest and paid rent are income transfers. Principal, collateral sales and new loans only move cash or claims. Rent reserved for either investment account is unavailable for direct household spending. Both groups absorb the actual quantity constraints.
7. **Close the market and accounts.** [Regional shortages, vacancy and funded purchases](market.md) affect quotes and the following construction plans. A quarter of construction time separates each delivered installation and its availability to occupants. Completed additions pass to the residual higher-group owner in kind. No sale proceeds are imputed. Net regional retirement reduces speculative title proportionately. The lower group holds a national pooled interest in residual homes, reduced on net national stock loss and limited to available units. Household land marks include only the share attached to completed homes. Public assets, unfinished work, company equity, future earnings and pensions do not enter the household wealth measure.

## People and cross-border spending

Use [national population](demography.md) on the first day of each quarter for reporting. For housing needs use the preceding opening stock and cumulative immigration plus net temporary-resident changes through the quarter before that stock. Relative to 7%, 17%, 76% opening stock weights for Vancouver, Toronto and the rest, respectively, allocate that migration signal at 12%, 30%, 58%. This shifts the geographic mix while preserving the stock-weighted national population index. Actual occupancy depends on opening vacancy and supply. Permanent admissions include status changes. The calculation cannot identify where a person settled. Give incremental international enrolments a 35% shared-housing discount using the same destination weights. No student or immigrant is added to population or payroll a second time. Births less deaths are recorded separately. Growth in labour supply remains the [measured labour path](../labour/README.md).

For a transparent scale for nonresident service orders, take lagged international program registrations times the most recent eligible international undergraduate fee, multiply by 1.5 for related spending and divide by four. Deflate at 2% a year from the opening, then express the result in lots using 580,000 reference purchases divided by opening Canadian household spending in dollars. The extra half is an assumed allowance for non-shelter goods and services. Higher education uses existing producers. There is no separate university production function. The proxy omits program mix, financial aid, public subsidies, travel and residency transitions. It is neither a count of unique students nor an observed export series.

The outside buyer spends only its opening cash. Resident imports up to the previous quarter's student order, limited by higher-group demand, replenish the education account. An additional 0.25% of the remaining budget buys other imports and credits the foreign investor. Earnings become available to bid next quarter. Imported lots use the domestic price. Local education deliveries compete with other orders. The foreign cash balance changes by the value of imports less exports, plus rent received, less net purchases of property. The [expenditure account](volume.md) adds exports and removes imports from resident final demand. Counting the same student twice in consumption and exports would violate the production identity.

## Matched experiments

| Case | Change from `housing` |
|---|---|
| `housing` | All mechanisms above. Overseas investors retain an outside inflation outlook of +2% |
| `transition`, `transition_same_parameters` | Previous engine with its archived settings or the new selection |
| `common_prior` | Set both fixed-base anchors to +2%. Require identical fiat histories |
| `global_money` | Foreign investors share the local annual forecast, including its feedback, instead of a fixed outside outlook |
| `no_haven_premium` | With shared expectations, remove the seven-point foreign preference for property. Keep rents, appreciation, rates and monetary incentives |
| `partial_foreign` | With shared expectations, halve the foreign target shares before funding and rationing |
| `high_inflows`, `high_inflows_global` | Allocate 2.5% of the remaining import budget to foreign investors with outside or shared beliefs. This is a spending share, unrelated to money issuance |
| `unchanged_preference` | Overseas investors target property worth 35% of marked wealth, independent of returns |
| `no_foreign_bids`, `no_speculation` | Set the overseas target or both speculative targets to zero, keeping the funding accounts |
| `no_new_flows` | Shut off the additional investor import flow. Preserve opening portfolios, rents and education trade |
| `pooled_capacity` | Pool all five stocks only in production, retaining the same normalization at the monetary split |
| `legacy_capital` | Restore earlier capacity normalization, project allocation and collateral rules together. Housing ceases to guide new starts |
| `current_income`, `previous_cash_target` | Use immediate growth in household orders or restore the previous corporate cash target |
| `no_equity_draw`, `no_new_mortgages` | Remove equity withdrawals alone or all new mortgage advances. Keep cash purchases and existing service |
| `fixed_shelter_need`, `uniform_settlement` | Hold housing needs at opening levels or locate inflows at opening weights. Retain the same labour and per-capita denominators |
| `no_student_channel` | Remove the shared-housing adjustment and education trade. Keep population, hours and the initial earmarked cash |

The main comparison holds the investor rule fixed across monetary systems. A second comparison changes the foreign rule for Bitcoin and holds the fiat reference at the outside outlook. This mixes the monetary and foreign assumptions. Within each arm, compare `no_haven_premium` and `partial_foreign` directly with `global_money`, and `high_inflows_global` with `high_inflows`. The two funding rates, targeting rules and response coefficients are illustrative. No legal status, crime, national origin or residency of actual investors can be inferred. These are tests of savings behavior under a shared outlook. They cannot measure migration of global capital or establish that money holds its value.

## Measurement

- [Chain Fisher consumption and GDP](volume.md) include actual and imputed shelter, valued at closing rents, even though cash rent settles on the opening market. Nominal shelter and current residential investment shares divide sums of their respective values by total nominal output over the interval. Resales contribute zero. The consumption deflator is a CPI proxy. Expectations, wages and policy continue to use the goods price. That distinction can matter as shelter prices change.
- Divide each quarterly growth factor by the corresponding population growth factor for the per-person series. Business productivity is real output excluding occupancy services, per utilized hour. Utilized hours equal normal hours times realized production divided by potential. Also report the rate using normal hours. This broad business proxy includes construction and goods bought by government. Compare annual changes with the separate Canadian business output-per-hour series. Equipment investment, hours and productivity are different measurements.
- Measure real cash purchasing power by the reciprocal change in the consumption deflator. For home prices and rents, report both growth since 2014 Q4 and closing real indices relative to 1997 Q1 = 100. This distinguishes price differences that accumulated before the development window. Use the national consumption deflator for all modeled regions. [Historical prices](observed.md) use local CPI, with Ontario and BC rent proxies. The new-home index omits resales and condominiums. The simulated stock includes older dwellings.
- The share of overseas wealth in property is a value ratio. The foreign share of completed housing is a lot count. Gross buys and sales sum the positive and negative regional legs. Net trades and changes in lots held can differ through attrition. Nominal cash or wealth levels in different monetary systems are unsuitable as comparisons of purchasing power.
- Disposable income includes after-tax payroll, enterprise dividends, bank distributions after retention and issuer remittances. Subtract paid rent and mortgage interest for the lower group. Add resident rent and interest to the higher group. The separate after-service cash measure also transfers principal. Compare real group flows divided by total population under fixed group weights. Flag nonpositive values and suppress growth for nonpositive endpoints. Unpaid rent and eviction risk need separate interpretation.
- [Household comparisons](distribution.md) retain residents' deposits and completed housing, offset the mortgage liability against the fund claim and exclude outside holdings. The narrower survey basket omits fund units. The 2017 survey comparison uses 2016 net income. Fixed borrower and investor groups do not re-rank with income. Housing, deposit and mortgage coverage are median closing resident balances divided by contemporaneous resident consumption on the 67 training transitions or 19 development dates. They are scale comparisons with the [earlier Canadian ratios](../transition/household.md).

## Search and interpretation

Use the [unchanged parameter search](../adaptive/methods.md#fit-and-calendars) for fiat alone, separately under uniform and downturn innovations. Use 32 study 1 worlds 141001–141032 for search and another 32, 141033–141064, for recheck. The eight criteria are the means and sample standard deviations of quarterly real consumption growth, GDP growth, their difference and four-quarter inflation. Training ends in 2013 Q4 with 67 quarterly changes and 64 inflation observations. Every absolute residual must be at most 0.20 percentage points and every simulation standard error at most 0.10 in both batches. With no joint pass, retain the best complete search candidate for diagnosis. Never use later results to improve its score.

Use the same selection for fiat, Bitcoin and the neutral label. Simulate 128 fresh study 1 worlds 142001–142128 for `housing`, `transition`, `current_income` and `pooled_capacity`. Use 128 study 2 worlds 143001–143128 through 2019 Q3 for all 22 cases. Growth and price comparisons use 19 dates from 2015 Q1. The investment comparison uses annual totals per lagged worker in 2014–16. Training and later results use revised inputs, first-release growth and separate price vintages as in the [inherited replay](../transition/methods.md). Input files are validated before slicing. The inherited loader validates a revised panel through 2019 Q4 and excludes that endpoint from scoring. The new distribution references enter reporting only.

Require every scheduled world to finish before reporting the corresponding arm or a contrast involving it. Keep failed paths. A complete path can still have an undefined ratio. The count on each estimate is the number of defined observations. Differences pair the same shock world. Simulation errors condition on the selected parameter vector and omit uncertainty about sources, fit and model design. The prior engine uses its own accounts, so its comparison combines behavioral and measurement changes.

## Extra efficiency check after selecting the settings

Both laws select positive efficiency drift. The [additional comparison](persistence.py) repeats the full case and stops applying the fitted drift from 2014 Q1. It retains every training close, all later measured hours and productivity inputs, stochastic innovations, capital positions, behaviour and policy rules. The alternate path is allowed to feed back through decisions after the cutoff. It is a sensitivity to extrapolation, not a new fit. It was specified after observing both calibration results. It does not change the original 22 cases or the acceptance rule.

## Sources and vintage

Adapted from Statistics Canada, [quarterly population estimates, migration, natural increase, postsecondary enrolments and tuition](demography.md), [new housing price and consumer price indices](observed.md), and [household economic accounts, Survey of Financial Security and Survey of Household Spending](distribution.md). Housing starts and vacancy data are from Canada Mortgage and Housing Corporation via Statistics Canada. Reference periods run from the 1995/96 school year and October 1996 vacancy survey through 2019 Q3 where available. Retrieved 30 December 2026. The study aligns dates, aggregates series, calculates growth rates and shares and uses explicit proxies. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence) · [Inherited sources and conventions](../transition/methods.md).

## Reproduction

Prepare the eleven inherited input folders using the [transition commands](../transition/methods.md#commands). Use fresh folders outside the repository. A second capture may reorder the distribution metadata. Each replay verifies raw response bytes against its own manifest. The report hashes those metadata rows sorted by vector ID using compact, key-sorted JSON. The other fourteen fingerprints refer to original bytes.

```sh
umask 077
new="$scratch/housing"
python3 -B -m studies.fit.housing.demography "$new/demography"
python3 -B -m studies.fit.housing.observed "$new/observed"
python3 -B -m studies.fit.housing.distribution "$new/distribution"
python3 -B -m unittest discover -s studies/fit/housing -t . -v
set -- "$scratch/data" "$scratch/external" "$scratch/industry" "$CANADA_WDS" "$CANADA_CPI" \
  "$scratch/adaptive" "$scratch/shares" "$scratch/renewal" "$scratch/continuity" "$scratch/formation" \
  "$scratch/transition" "$new"
python3 -B -m studies.fit.housing.fit "$@" "$scratch/housing-search" --jobs 8 \
  > "$scratch/housing-calibration.json"
python3 -B -m studies.fit.housing "$@" "$scratch/housing-worlds.jsonl" --jobs 5 \
  --calibration "$scratch/housing-calibration.json" > "$scratch/housing-report.json"
python3 -B -m studies.fit.housing.persistence "$@" "$scratch/housing-persistence.jsonl" --jobs 2 \
  --calibration "$scratch/housing-calibration.json" > "$scratch/housing-persistence.json"
python3 -B -m studies.fit.housing.trading "$@" "$scratch/housing-trading.jsonl" --jobs 3 \
  --calibration "$scratch/housing-calibration.json" > "$scratch/housing-trading.json"
```

Omit the fit command and `--calibration` to run the published selection. Keep raw captures, search records and per-world logs outside Git.
