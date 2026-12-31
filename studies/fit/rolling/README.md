# Which Canadian forecast errors travel across models?

**The repeated miss in 2015 survives a change of vintage. The proposed explanation still needs a test.** Two and four quarters ahead, Bank of Canada staff projected too much business investment growth, too much import growth and too little housing investment growth in all four quarters. All three errors exceed 0.1 percentage points each time. Our own model has an additional problem. Even a one-quarter projection can be far off, and resetting observed stocks independently can make matters worse.

We retain the [uninterrupted 90-quarter exercise](../fiscal/README.md), its failed checks and the pause on monetary comparisons. The new joint calibration passes only one of eight checks under each shock distribution. These are exploratory results through 2019 Q3. Canadian validation remains open.

## Two mechanisms worth trying to falsify

The [Bank's 2016 postmortem, Tables A1.8 and A1.9](https://www.bankofcanada.ca/wp-content/uploads/2016/07/san2016-10.pdf#page=24) gives a useful restriction on any explanation. In 2015 the Bank, IMF and Consensus overpredicted annual real growth by 1.3, 1.2 and 1.3 points respectively on the year-ahead measure. The Bank's business investment contribution fell 1.9 points short, exports 0.8 short, housing came in 0.4 higher and weaker imports added 1.4 points relative to forecast. Only the Bank supplies that breakdown here. The numbers are contributions to annual GDP growth. Our quarterly exercise below uses growth in each component itself, with the opposite error sign.

1. **Who lost purchasing power, and what were they about to buy?** A producer can keep producing oil at a lower price and abandon its next investment. Cancel a C$100 imported machine and expenditure on equipment and the import deduction both fall by C$100. The direct net GDP effect is zero before installation, margins and domestic supplier effects. From 2014 Q2 through 2016 Q2 real Canadian GDP rose 1.37% while real GNI fell 1.35% and the terms of trade fell 8.99%. A model using GDP as its demand signal misses much of that income loss. Aggregate import volume actually rose 0.38% between those endpoints, so the buyer and type of import matter. [Income and US transmission](foreign.md)
2. **What could still be cancelled?** At the same oil price, one company is bringing a completed project on stream and another is shelving the next phase. A presold apartment building may continue through a fall in current income. Alberta starts fell 39.6% from 2014 to 2016, completions only 3.3%. Ontario starts rose 26.7%. A national housing response to the average income shock conflates new decisions, existing obligations and geography. The [energy market review](https://neb-one.gc.ca/en/data-analysis/energy-markets/archive/energy-market-dynamics/2015/index.html) and [CMHC Toronto outlook, p. 2](https://publications.gc.ca/collections/collection_2015/schl-cmhc/nh12-58/NH12-58-2015-2-eng.pdf#page=2) describe contemporary commitments. [Regional test](regions.md)

These hypotheses connect several different difficulties. [Justiniano and Preston](https://doi.org/10.1016/j.jinteco.2010.01.001) struggled to reconcile Canadian and US co-movement with prices and exchange rates. [CANVAS, Table 5](https://doi.org/10.1016/j.jedc.2024.104986) gains on some investment and import forecasts while struggling with short-run consumption and longer-run export forecasts. [Regional evidence](https://www.bankofcanada.ca/2018/11/staff-working-paper-2018-56/) points to income transmission beyond producing provinces. These are different tests. They do not establish one common cause. Shared oil and foreign-demand surprises, revisions and different assumptions about the future can generate similar errors. Neither hidden capital flows nor any particular financing source can be inferred from these signs.

**Identification comes first.** The observed divergence, its accounting sources and its cause are distinct findings. A model can predict a change for the wrong reason. It can also miss a well-identified historical shock. Assess the evidence for the historical mechanism independently of any simulated improvement.

A discriminating follow-up would date project approvals, deferrals, equipment orders by buyer, residential presales and financing renewals as they became known. Compare exposed and less-exposed buyers, and uncommitted and committed projects within each region. Hold the prior forecast and information date fixed. The first hypothesis loses support if exposed firms' imported capital orders do not move with spending. The second loses support if decision stage and funding dates add no predictive information once income and region are accounted for. Separately, model validation would require gains in the components without losing the GDP, inflation and consumption comparisons.

## 1. Rolling starts alongside the long simulation

[CANVAS, section 4](https://faculty.sites.iastate.edu/tesfatsi/archive/tesfatsi/CANVASCanadianBehavioralABM.HommesEtAl2025.JEDC.pdf) reports 39 initializations in 2010–19 and 500 simulations per case. We adopt its repeated starts and one, two, four, eight and twelve quarter horizons. The structural comparison uses **19** origins from 2014 Q4 through 2019 Q2 and 32 paired draws per shock law. Earlier dates would overlap fitting or the bridge. We stop before the evaluation period. We can restore selected aggregate stocks, prices and signals. Many loans, firms and contracts remain simulated. This is a partial replication of the method.

[Opening interventions and failed paths](engine.md) · [Aggregate errors](score-report.json)

| GDP growth RMSE in points | 1 step | 2 | 4 | 8 | 12 |
|---|---:|---:|---:|---:|---:|
| Available targets | 19 | 18 | 16 | 12 | 8 |
| Carried state, uniform | 0.693 | 0.517 | 0.610 | 0.681 | 0.483 |
| Reset issuer bonds | 0.693 | 0.440 | 0.577 | 0.661 | 0.778 |
| AR(1) on dated Canadian GDP | 0.455 | 0.398 | 0.382 | 0.313 | 0.315 |

At four steps, resetting issuer bonds lowers consumption error from 0.862 to 0.388 and the consumption–GDP gap error from 0.913 to 0.493. Inflation worsens slightly. With demand and CPI signals also reset, matching the broader corporate inventory stock to model finished goods raises first-quarter predicted GDP growth at the first origin from +0.87% to +26.30%. Production rebuilds the depleted model stock. A separate attempt to impose observed government cash balances fails in 1,215 of 1,216 openings. All 4,669 failed horizon entries remain in the record. These results point to immediate decisions and inconsistent starting states as well as long-run drift. They cannot apportion the error between them.

## 2. What forecasters knew and when

[Bank archive and definitions](bank.md) · [Statistics Canada dated expenditure releases](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043101) · [Scoring](score.py)

We obtained 39 staff vintages with 54,269 observations, and 20 historical releases of 13 expenditure components with 1,610 quarterly growth rows. A second capture of each produced identical ledgers and scores. Target growth uses two levels in the **same first release**. CPI is four-quarter growth in quarterly average all-items prices. The staff series can differ in adjustment and rounding. Personal consumption includes nonprofit institutions serving households. Business investment combines nonresidential structures, machinery and equipment with intellectual property. Government combines purchases and public fixed investment. Adding chained levels for these three growth proxies is an approximation. The model’s household-only series stays separate.

The quarter of the Bank vintage is lead zero, a nowcast. Its latest historical quarter is one period earlier. The structural model counts from that historical quarter. Thus structural step four corresponds to staff lead three. A one-quarter-ahead staff forecast for 2015 Q1 comes from the 2014 Q4 vintage. The exact internal forecast day, staff judgment and private information are unavailable.

### Same 19 targets at every staff lead

Each comparison uses the contemporaneous staff archive, fitting only observations before the vintage quarter, from 1997 Q2. Controls repeat the latest observation, average history, fit one lag separately or use a joint eight-variable VAR(1). A restricted VAR adds selected trade, housing, income and demand lags to own history. [Its restrictions](score.py) were chosen during exploration. Forecasts recurse without observed intermediate outcomes. Staff GDP growth RMSE at leads 0, 1, 2, 4 and 8 was 0.228, 0.342, 0.394, 0.416 and 0.418 points. The separate AR(1) gave 0.455, 0.428, 0.441, 0.428 and 0.426.

Count a joint error when the business and import growth forecasts exceed the release and housing growth falls short. All biases below are forecast minus release, in nonannualized quarterly percentage points. The stricter count requires all three absolute errors to exceed 0.1 point. It is an after-the-fact sensitivity, as is rescoring against the 2019 Q3 vintage.

| Staff lead | Business bias, 2015 | Housing bias | Import bias | Signs in 2015 | Strict, 2015 | Strict, next 15 | Strict, 2015 rescored |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nowcast | +0.398 | −0.461 | +0.497 | 0/4 | 0/4 | 3/15 | 1/4 |
| 1 | +1.714 | −0.791 | +1.005 | 4/4 | 2/4 | 2/15 | 2/4 |
| 2 | +3.452 | −0.799 | +1.870 | 4/4 | 4/4 | 4/15 | 4/4 |
| 4 | +4.527 | −0.877 | +2.337 | 4/4 | 4/4 | 4/15 | 4/4 |
| 8 | +3.980 | −0.348 | +2.074 | 4/4 | 3/4 | 4/15 | 3/4 |

At lead one the Bank already anticipated declining business investment each quarter of 2015. The surprise was the depth. The Q3 business miss was only 0.032 point and the Q4 housing miss only −0.063. Removing intellectual property leaves three directional matches at lead one and all four at leads two and four. The individual autoregressions have zero joint matches at leads one and two in 2015, despite worse GDP RMSE. The housing mean absolute error actually rises from 0.791 at lead one to 1.190 in the nowcast. Four selected quarters and overlapping projections cannot establish a stable relationship.

### Structural branch restricted to archived updates

The [published information comparison](published.py) keeps the PR #19 training case through 2013 Q4. The **only** new observations used in decisions thereafter come from history before each staff vintage. At each prior quarter, translate reported personal consumption growth into the change in order lots used for planning, adjusting for the model's consumption conversion. Preserve paid orders and cash. Rescale the last five CPI levels to the model price level and invert USD per CAD for the import-price rule. Use the last historical exchange rate for later forecasts, with no more updates to prices or order signals. Let firm orders, prices, loans, defaults, government budgets and expectations continue from the resulting state.

Keep the last staffing, labour growth, trade oil index and import price inputs. Hold the population level, zero new migration and demographic flows, and neutralize new external investment shocks, external demand surprises and employment deterioration. Freeze the primary purchase schedule at its training setting. These restrictions sacrifice actual news about the oil decline and labour markets. They isolate an information disadvantage in the earlier comparison. Revised training data, hindsight in designing the model, CPI coverage and additional contemporaneous staff information remain limitations. This is a retrospective comparison on matched dates. The statistical controls use the same published historical vintage and have access to its full set of eight series.

[Forecast errors by horizon and shock law](published-report.json) include comparisons to persistence, the expanding mean, the two autoregressions, the restricted alternative and a 2% CPI forecast. Compare common GDP and CPI targets. At the longest horizon only two staff pairs are available. Earnings, consumption and balance-sheet definitions cannot be harmonized by a change in forecast date.


| Steps from last observation | Staff lead | Matched targets | GDP model | GDP AR(1) | GDP staff | CPI model | CPI AR(1) | CPI staff | CPI at 2% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0 | 19 | 0.560 | 0.455 | 0.228 | 0.495 | 0.366 | 0.135 | 0.570 |
| 2 | 1 | 18 | 0.525 | 0.398 | 0.316 | 0.960 | 0.435 | 0.333 | 0.544 |
| 4 | 3 | 16 | 0.545 | 0.382 | 0.396 | 1.784 | 0.399 | 0.435 | 0.465 |
| 8 | 7 | 12 | 0.552 | 0.313 | 0.292 | 1.990 | 0.408 | 0.425 | 0.410 |
| 12 | 11 | 2 | 0.117 | 0.367 | 0.252 | 2.100 | 0.158 | 0.152 | 0.153 |

All errors are root mean square errors in percentage points. The table uses uniform shocks. All 1,216 origin–law–world branches complete. This comparison includes extra intermediate dates to align with the staff leads. Updated CPI lags enter measured inflation mechanically for the first three quarters. At step four **all** four price changes are simulated. The price forecast falls far behind a constant target well before the end of the long simulation. At twelve steps the two available observations cannot establish that the model has an advantage.

## 3. Public finances

[Reconstruction and debt management](finance.md) · [Estimates](finance-report.json)

The OECD-inspired financing exercise separates federal and regional issuers, asset purchases, maturities, gross borrowing and service costs. It distinguishes federal, provincial and local reported flows. Following the PBO's sector boundaries, separate CPP and QPP current balances reconcile to pooled net financial investment in all 91 quarters. A combined balance sheet cannot identify either plan's asset holdings. The gross issuance control comes close to 2007 Q1 federal debt (18.26% of GDP versus 18.04%) while accumulating 19.80% in cash against 0.27% observed. The combined financing change overshoots debt. This conditional replay holds operating requests and available bids fixed. It still needs endogenous pension portfolios, private sector feedback and a provincial breakdown of the regional issuer.

## 4. Inventories and business imports

[Inventory and production rules](production.md) · [Paired estimates](production-report.json)

Firms pay for inputs and imported equipment, use previously delivered stock, and install only funded lots. At unchanged parameters over 32 uniform draws, structures and equipment per worker fall 22.39%, near Canada's 23.25%. Quarterly GDP and inventory variability deteriorate. The apparent fit weakens considerably when the revised rules are recalibrated. There is no basis for selecting the fixed-parameter result just because it comes close.

## 5. Real national income and US transmission

[Income bridge and foreign trade](foreign.md) · [Estimates](foreign-report.json)

We add published real GNI, GDI, GDP and the terms of trade, compare investment predictors and bring US imports, equipment demand, import prices and terms of trade into the simulation. Adding terms of trade to GDP lowers investment forecast error from 9.97 to 7.78 annual log points. Replacing GDP with GNI alone gives 8.59. In an export regression, adding US expenditure measures reduces error from 2.08 to 1.96. Inside the simulation all 152 examined world-quarters hit the same foreign cash limit, leaving total exports insensitive to the improved demand signal. Modelling foreign financing and primary income is still necessary. The simulated trading gain is only a partial income measure.

## 6. Housing and resource exposure by province

[Ten-province housing exercise](regions.md) · [Estimates](regions-report.json)

The regional model separates starts, completions and units underway. It allocates resource receipts through bilateral trade and public transfers with conserved cash under explicit distribution assumptions. Including the construction pipeline with trade and grants improves the national stock error from 5,371 to 4,700 units compared with repeating last year's quarter. The simpler rule wins on starts and completions. These are separate housing forecasts. Incorporation into the national accounts requires common prices, construction costs and financing.

## What happened after recalibration?

[Joint fit](joint-calibration.json) · [Fresh replay](joint-report.json) · [Reference results](../fiscal/README.md)

Combine the new import and inventory rules with US expenditure components, import prices and the terms-of-trade investment response. Keep the public finance and regional tests separate to avoid counting the same transfer or building twice. Measure the market's inherited intermediate use after the public service split. Deduct it from the opening value used for GDP, bond face and the subsequent grant formula. The opening use is imputed. At the old gross fiscal scale, the uniform refit yielded +0.497% GDP growth and −21.61% business investment per worker. That sensitivity shows how dependent the result is on initialization.

| Measure | Canada | PR #19 uniform | Refit uniform | Refit downturn |
|---|---:|---:|---:|---:|
| Real consumption growth, q/q | 0.540% | 0.539% | 0.460% | 0.458% |
| Real GDP growth, q/q | 0.422% | 0.686% | 0.354% | 0.351% |
| Consumption less GDP growth | +0.118 pp | −0.148 pp | +0.106 pp | +0.108 pp |
| Annual inflation | 1.652% | 0.955% | 0.507% | 0.523% |
| Total fixed investment per worker | −10.84% | −5.19% | +0.81% | +0.87% |
| Business structures and equipment per worker | −23.25% | −5.84% | −14.04% | −14.01% |
| Housing per worker | +6.47% | −6.96% | +26.46% | +26.56% |

Growth measures average 2015 Q1–2019 Q3. Investment compares calendar 2014 with 2016, using contemporaneous employment. Model prices use a consumer deflator. All 48 settings fail for each shock distribution. The best-ranked failed setting is index 36 in each case. Only the mean gap passes on search, confirmation and fresh training. The unchanged grid uses 32 draws per setting, 32 confirmation draws and 128 separate draws per law in each fresh sample. The uniform development GDP growth RMSE is 1.219 points and the gap RMSE is 1.381. Even the small mean gap error conceals large quarterly errors. Do not promote this fit.

## Can behaviour change with the rules?

The [target schedule](regimes.py) changes the policy rule and announced anchor at the beginning of a specified quarter. Observed price changes update beliefs. In the learning variant, credibility shifts toward whichever has predicted annualized quarterly inflation more accurately, the announcement or accumulated experience. The learning speed is an assumption. Contracts and balances carry over through the switch.

The synthetic target rises from 2% to 3% for eight quarters beginning in 2015 Q1 and returns to 2%. Compare each case to a stable target with the same learning rule and shocks since 1997. With fixed credibility the average expected inflation response in uniform histories is +0.496 point, and four-quarter consumer price inflation rises 0.325 point. With learning these changes are +0.091 and +0.058. The rate stays at the floor during the exercise. A separate test away from the floor verifies rate transmission. Both the credibility history before the change and subsequent learning matter. This is a [fiat thought experiment](regimes-report.json), with 128 histories per law, and makes no claim of a historical Canadian target change or effects under another standard.

## Reproduce the comparison

Use Python 3.12 with the repository dependencies. Follow [the fiscal instructions](../fiscal/reproduction.md) through `set --` for the fourteen input directories. Use a new external directory `$scratch` for results. First follow [the Bank steps](bank.md), [the rolling engine steps](engine.md) and [the foreign inputs](foreign.md) to build `bank-cache`, `rolling-engine.json` and `foreign-inputs` in that directory. The linked finance, production, regional and foreign studies document their individual replays. Keep all raw captures, forecasts by date and individual paths outside the checkout.

```sh
umask 077
python3 -B -m unittest discover -s studies/fit/rolling -t . -v
python3 -B -m studies.fit.rolling.targets "$scratch/releases" --capture
python3 -B -m studies.fit.rolling.score "$scratch/bank-cache" "$scratch/releases" \
  "$CANADA_CPI" "$scratch/rolling-engine.json" "$scratch/ledger.json" > "$scratch/scores.json"
python3 -B -m studies.fit.rolling.published "$@" "$scratch/vintage" \
  --bank "$scratch/bank-cache" --releases "$scratch/releases" --jobs 4 > "$scratch/vintage.json"
python3 -B -m studies.fit.rolling.regimes "$@" "$scratch/regimes" --jobs 4 > "$scratch/regimes.json"
python3 -B -m studies.fit.rolling.joint "$@" "$scratch/search" --international "$scratch/foreign-inputs" \
  --jobs 4 > "$scratch/joint-calibration.json"
python3 -B -m studies.fit.rolling.joint "$@" "$scratch/runs" --international "$scratch/foreign-inputs" \
  --jobs 4 --calibration "$scratch/joint-calibration.json" > "$scratch/joint-report.json"
```

For an offline run, omit the capture command. The score report is keyed by steps from the last historical quarter under `scores` and by forecast leads from the staff vintage under `leads`. Study design, source definitions and the retrospective nature of these comparisons matter more than the simulation draw count. See the [implementation and review record](../../../docs/exec-plans/completed/canadian-rolling.md).
