# Reproduce the fiscal experiment

Begin with [the PR #18 source instructions](../public/reproduction.md). Its thirteen ordered input directories supply the same data vintages for both model versions. Keep the original captures, manifests, search rows, trajectories and logs outside this repository. Use a fresh output directory on each run. Python 3.12 was used for the reported runs. The examples assume that `scratch` is an external directory and `new` is the earlier housing input.

## Inputs and entry points

The first command fetches a bounded [fiscal panel](sources.md). Omit it for offline work with matching archived inputs. Run the additional [payroll](payroll.md) and [import use](import_use.md) checks separately to reproduce the descriptive estimates.

```sh
public="$scratch/public-inputs"
fiscal="$scratch/fiscal-inputs"
python3 -B -m studies.fit.fiscal.sources "$fiscal/government" --capture --split training --split retrospective
python3 -B -m studies.fit.fiscal.sources "$fiscal/government" --split training --split retrospective
python3 -B -m unittest discover -s studies/fit/fiscal -t . -v
set -- "$scratch/data" "$scratch/external" "$scratch/industry" "$CANADA_WDS" "$CANADA_CPI" \
  "$scratch/adaptive" "$scratch/shares" "$scratch/renewal" "$scratch/continuity" "$scratch/formation" \
  "$scratch/transition" "$new" "$public" "$fiscal"
python3 -B -m studies.fit.fiscal.fit "$@" "$scratch/fiscal-search" --jobs 8 > "$scratch/fit.json"
python3 -B -m studies.fit.fiscal.replay "$@" "$scratch/fiscal-paths" --jobs 8 \
  --calibration "$scratch/fit.json" > "$scratch/replay.json"
python3 -B -m studies.fit.fiscal.evidence "$scratch/replay.json" > "$scratch/report.json"
python3 -B -m studies.fit.fiscal.accounts "$@" --jobs 3 \
  --calibration "$scratch/fit.json" > "$scratch/accounts.json"
```

For the initial cash-flow stress design use the same input list, with separate archives and `--stress` on both estimation and replay. The `flow_stress` control in the reference report instead keeps the reference fit fixed.

```sh
python3 -B -m studies.fit.fiscal.fit "$@" "$scratch/stress-search" --stress --jobs 8 > "$scratch/stress-fit.json"
python3 -B -m studies.fit.fiscal.replay "$@" "$scratch/stress-paths" --stress --jobs 8 \
  --calibration "$scratch/stress-fit.json" > "$scratch/stress-replay.json"
python3 -B -m studies.fit.fiscal.evidence "$scratch/stress-replay.json" > "$scratch/stress-report.json"
```

## Selection and timing

The [previous grid and loss](../public/reproduction.md#selection-rule) are unchanged. Each of two shock distributions uses 48 joint settings and 32 training histories per setting. The histories cover 67 quarterly and 64 annual growth observations through 2013 Q4. Each of the eight checks requires an absolute error of at most 0.20 percentage points and a Monte Carlo standard error of at most 0.10. A failed history disqualifies the candidate. Qualifying candidates take precedence. Rank complete cases by the scaled errors in the four mean and volatility pairs, plus the two auxiliary annual means for real pay and productivity. Retain the lowest-loss complete case as a diagnostic if none passes.

* Search uses 161001–161032 and confirmation uses 161033–161064 for the selected case only. Fresh training uses 162001–162128.
* The two designs use matching draws. The [amendment](../../../docs/exec-plans/completed/canada-fiscal.md) followed a failure on training data. Reusing the draws makes the comparison paired, and limits the independence of the second confirmation.
* Conditional development uses 163001–163128 under study address 2. Matching includes the full path from the 1997 Q1 opening through 2019 Q3. There are 19 scored observations in 2015 Q1–2019 Q3. First-release quarterly real consumption and GDP are compared with the model's chain volumes. Annual CPI growth is compared with annual growth in its consumption deflator. The 2014 bridge supplies lags and the base for investment per worker. That calculation uses contemporaneous employment and revised investment. Annual accounts cover complete calendar years 2014–18.
* The training case and prefix of the extended case must agree. The search reads the training fiscal window. Development uses revised data, including lagged employment, public staffing, population and external conditions. This is a retrospective conditional exercise. It cannot establish performance on genuinely new observations. The evaluation period remains closed.

## Fiscal closure

At the first quarter-end, split the [earlier public accounts](../public/services.md) using [issuer data and valuation assumptions](issuers.md). Scale opening debt to the nominal output reconstructed after the split. Commercial bank reserves already exist at that point. A portion backs opening federal holdings. No deposit is created for the inherited portfolio. New primary purchases, redemptions, coupons and delayed remittances change the reserve counterpart thereafter.

The opening federal share of fixed capital expenditure is 20.65%. Allocate the remainder across the three earlier regional project groups in their original proportions. Existing capital and already prepared projects remain on a physical ledger. Federal services have their own budget. The second budget pools provincial and territorial services, education and municipalities. A project is requested as population changes, enters the appropriate preparation queue, becomes due, and must have both funds and available goods. Deferred lots stay due. Their repeated presentation can make the sum of unfunded requests very large. That sum is neither a flow of new investment nor a fiscal deficit.

The [program](programs.md) planner assigns EI and child payments to the federal budget. It splits pensions by the initial 49.43% old-age share. Grouping the remaining retirement benefits with the regional budget is a financing simplification. The grant starts at 3.081% of quarterly nominal GDP and subsequently follows the price quote and lagged population. It is mandatory after federal debt service, increases regional receipts, and cancels on consolidation. Each budget pays its own payroll and benefits. Procurement and newly scheduled projects share remaining goods funding. Older capital claims can draw on any additional room. Unused authorizations return to the correct treasury.

Market payroll and prior dividend taxes use the federal income tax share of 62.02%. The broad levy uses the federal production and import tax share of 38.04%. Employee withholding stays with the paying authority. The reference uses the prior 19% levy sensitivity on lagged purchases and a separate 13% control. The levy retains the payroll cap and subtracts one quarter of the two treasuries' combined carried cash. One issuer's surplus can therefore reduce the other's revenue. These shares determine who collects each tax. Marginal tax rates remain assumptions. The [payroll data](payroll.md) check the scale of the base.

The [two auctions](issuers.md) share available domestic and foreign cash. The domestic liquid participation limit is 10% instead of the earlier 20%. The separate federal and regional offers use a 50 basis point regional spread. Existing private holders are willing to exchange eligible principal in full by default. At the stated offers this hurdle always clears. Foreign renewal can therefore occur even if no new foreign bid passes the currency hurdle. The Bank of Canada can take a dated share of actual federal issues only. The PR #18 ceiling based on program spending no longer applies. Disabling primary purchases preserves inherited holdings through maturity. The [foreign portfolio](external.md) segregates liquidity from trade and from real estate title funds. Interest, principal and grants have to settle. There is no balancing buyer.

## Reading the reports

The calibration files give the acceptance result and score for every setting. Each estimate includes the defined count and simulation error. A missing denominator suppresses a mean even when some histories have valid values. A financing interruption suppresses the whole case and any contrasts requiring it. The public files group failure reasons by completed quarters. The external replay rows retain their individual identifiers. All ordinary paired estimates subtract the revised reference. The factorial effects use both responses active minus each single response disabled plus both disabled, within the same history.

The field `provincial` refers to the pooled regional account in the simulation. Historical provincial and territorial data exclude local government. The [source note](sources.md#negative-federal-capital-observations) identifies negative historical federal capital entries in 2014 Q2 and 2019 Q2 that cannot occur in the physical delivery model. For an alternative comparison, [annual accounts](accounts.json) also show general government less federal expenditure alongside the narrower recorded series. Current-price expenditure and capital formation measure outcomes. They cannot identify the legislative appropriation decision or its date. Operating consumption includes depreciation. The historical receipts comparison subtracts bilateral transfers from regional gross revenue. Other revenue types exceed the model's assigned taxes and withholding. Gross historical interest covers other debt instruments. Total bond comparisons use federal and provincial issuer book values only, without consolidating across creditors.

Nominal flows are sums over the window divided by total nominal GDP. Stock ratios for bonds average quarterly face divided by four times that quarter's nominal GDP. The analogous foreign investor cash ratio is GDP-weighted. The import-use breakdown reallocates paid cash for measurement only. It cannot change prices, payroll or investment. [Private project controls](projects.md) separate price signals from the consequences of financing and allocation. Full-version comparisons combine several changes. Individual switches measure within-model sensitivity and cannot identify a Canadian policy effect.

## Verification

The two designs use 6,144 search histories and 128 confirmation histories in all. The original flow rule adds 6,400 fresh training and development attempts. The revised rule adds 6,656, including the extra fixed-parameter stress comparison. The former has 512 interruptions and the latter 256. These counts include paired interventions and common shocks. They do not count independent samples of Canadian history. The annual accounts reuse 256 of the revised histories.

Two captures matched for all 4,550 fiscal observations and separately for the 272 payroll observations. A clean replay with a second capture reproduced all four selected confirmation samples and four histories in each of the 102 fresh groups, including interrupted cases. Recomputing the estimates and matched differences from the complete archives checked 7,584 point estimates and 7,872 contrasts. The annual historical comparisons, import weights and payroll ratios were checked separately.

Independent Astra 6.3 reviews covered economic assumptions, accounting, source handling and numerical replication. They identified incorrect issuer labels on failures, inherited controls that were ignored and an implicit fallback for missing employment signals. The corrections have regression tests. The review also identified limits to the interpretation of provincial coverage, foreign renewal and negative fixed investment. These are internal research checks. They confer no external endorsement or scientific pass.
