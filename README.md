# Monetary Standards Lab

**Would a Bitcoin standard improve life for households, and which institutions would make the difference?**

Assume reliable everyday payments on a capable second layer. Start the investigation where an abstract monetary rule becomes concrete. A family loses income just as a loan payment comes due. Who takes the loss, who still gets credit tomorrow, and does the answer change if the settlement asset cannot expand?

This is a **research prototype**. It includes worked financial examples, a source inventory and an executable benchmark. A complete economic simulator, calibrated estimates and preregistered tests are future work. Nothing in this repository establishes that either monetary standard improves welfare.

[Read the full plan](PLAN.md) · [Inspect the scientific protocol](docs/RESEARCH.md) · [Start an implementation task](AGENTS.md)

**Research priority from PR #17 onward** · Improve the Canadian fiat backtest first. The [saved Bitcoin experiments](PLAN.md#bitcoin-experiments-at-pr-17) remain exploratory. Bitcoin may lag behind new fiat work until we bring both models back to the same level of detail and rerun them together.

**[Can economic news guide investment decisions?](studies/fit/direction/README.md)** · Test [surprises against raw changes](studies/fit/direction/portfolio.md), [contraction warnings](studies/fit/direction/warnings.md) and [trade policy](studies/fit/direction/events.md). Record [future scores](studies/fit/direction/prospective.md) separately.

**[What do new releases tell us about Canada?](studies/fit/pulse/README.md)** · The first month of GDP data improved estimates of quarterly growth. Follow [the changing odds of contraction](studies/fit/pulse/conditional.md), [what markets expected](studies/fit/pulse/pricing.md) and [what a delayed investment decision earned](studies/fit/pulse/returns.md).

**[Where does delayed spending go?](studies/fit/execution/README.md)** · A department’s history helps predict the quarterly split of its capital spending. The annual amount remains uncertain. Compare documented transfers with actual use, follow [new indicators](studies/fit/execution/pulse.md) separately and [test the next annual revision](studies/fit/execution/prospective.md). The growth forecast is unchanged.

**[Can disclosure timing improve the Canadian forecast?](studies/fit/disclosure/README.md)** · Earlier figures in the provincial accounts helped anticipate revisions. Individual project dates helped locally. Political timing and investment commentary failed to improve the broader forecasts. [Check revisions separately](studies/fit/disclosure/watch.md) while keeping the one-year forecast intact.

**[Which growth forecast survived revision?](studies/fit/signals/README.md)** · Extending the population trend improved the simulation's first-release GDP forecast. A fixed 2% forecast did better on revised data. The tested corrections to the simple forecast failed. [Check new releases](studies/fit/signals/live.md) and [monthly indicators](studies/fit/signals/monthly.md).

**[Can we forecast Canadian growth a year ahead?](studies/fit/yearahead/README.md)** · Across 15 overlapping outcomes, the integrated forecast barely improves on a simple GDP projection. The rolling simulation misses the growth rate but tracks some changes in its direction. [Issue a forecast from one dated snapshot](studies/fit/yearahead/issue.md) with historical error ranges and a review calendar.

**[Why forecasts missed Canadian investment in 2015](studies/fit/rolling/README.md)** · Rolling Canadian starts and archived Bank forecasts show how the errors change as the forecast date approaches. The refitted fiat model captures the sign of the consumption–GDP growth gap but passes only one of eight training checks. [Government finance](studies/fit/rolling/finance.md) and [regional housing](studies/fit/rolling/regions.md) remain separate experiments.

**[Why Canadian public investment stalls](studies/fit/fiscal/README.md)** · Separating federal and regional budgets restores some construction but leaves regional investment far too low. The model also retires all federal bonds before the comparison window. The revised study passes two of eight training checks under each shock distribution. Canadian validation stays open.

**[Public investment, financing and trade](studies/fit/public/README.md)** · The new fiat rules put public projects and business investment on separate budgets. The headline investment decline is close to Canada's, but the reference simulation stops delivering public capital. Neither calibration passes. [Test budget priority and bond purchases](studies/fit/public/README.md#why-public-projects-stopped).

**[Housing, population and monetary savings](studies/fit/housing/README.md)** · Both fiat calibrations pass all eight training checks but overstate later growth. Investment now falls in 2014–16, with the wrong mix of housing and business assets. Explore [foreign demand for property](studies/fit/housing/investors.md), [mortgage debt and wealth](studies/fit/housing/wealth.md) and [the extra growth assumption](studies/fit/housing/persistence.md).

**[Working capital and business recovery](studies/fit/transition/README.md)** · The revised opening keeps all ten firms operating. Uniform fiat inflation moves closer to Canada, while consumption and GDP grow too quickly. [Why the model still fails](studies/fit/transition/search.md) and [what happens when suppliers close](studies/fit/transition/recovery.md).

**[Opening balances and investment decisions](studies/fit/formation/README.md)** · Reconstructing eight quarters of transactions brings the first GDP change closer to Canada. Two modeled construction firms fail, leaving 45.53% of funded equipment orders unfilled in the uniform fiat comparison. [Changing suppliers](studies/fit/formation/routing.md) improves inflation and worsens investment. All 604 settings miss the historical criteria.

**[Continuing credit and production timing](studies/fit/continuity/README.md)** · Established customer credit reduces the opening contraction. Smoother planning improves the quarterly GDP path, but average growth is too high. Broad Canadian investment per worker falls 10.84% while the revised uniform fiat run rises 9.48%. [Trace the payroll rebound and investment decisions](studies/fit/continuity/diagnosis.md).

**[Project renewal and working capital](studies/fit/renewal/README.md)** · The renewal model tracks average Canadian growth closely under uniform shocks. GDP swings too sharply, inflation runs high and investment per worker rises 2.27% as Canada’s nonresidential measure falls 18.58%. [Trace the opening contraction and the fixed-stock investment shutdown](studies/fit/renewal/diagnosis.md).

**[Adaptive expectations and corporate finance](studies/fit/adaptive/README.md)** · The ten-firm model brings average growth closer to Canada but misses inflation and the investment decline. All ten businesses can stop investing together. See [why the averages mislead](studies/fit/adaptive/diagnosis.md).

**[Project cancellations, supplier payments and bank losses](studies/fit/firms/README.md)** · Canada’s investment per worker fell 18.58% in 2014–16. The recalibrated fiat model predicts a 2.98% increase under uniform shocks. A lost order can trigger a default in a stress test, but no firm fails in the main historical replay.

**[Industry investment and supplier orders](studies/fit/network/README.md)** · Canada’s investment per worker fell 18.58% over two years. Five simulated industries produce a 3.56% increase under uniform fiat shocks. Trace the missed contraction through supplier orders, postponed projects and credit decisions.

**[Canada’s 2015–16 investment decline](studies/fit/investment/README.md)** · Direct oil and gas extraction accounted for 85% of the national drop in 2015 and 41% in 2016. The recalibrated model captures a small first-year decline and misses the second. Inflation improves while growth runs too high.

**[Canadian labour and productivity](studies/fit/labour/README.md)** · Measured labour inputs brought average consumption growth closer to Canada’s but worsened the quarterly fit. Real investment per worker fell in Canada and rose in the simulations. Compare the nine specifications and inspect the original control.

**[Population, credit and production](studies/linked/README.md)** · In a synthetic economy shrinking to 14% of its initial population, Bitcoin produced more in the last quarter of all 32 histories. Fiat produced more across the full century in 31 of those same histories. The comparison includes mortgage losses, lending constraints, pensions and a sensitivity to hardship affecting births.

**[Sequential experiment grid](studies/grid/README.md)** · Inspect 180,586 synthetic cases covering inflation expectations, credit, redemption, population, mortgages, pensions and mobility. The ordered design keeps incomplete outcomes visible.

**[Canadian growth and inflation](studies/fit/growing/README.md)** · Two versions of a shared growing economy meet eight retrospective training tolerances on new simulations. Both overstate average growth and inflation over 2015 Q1–2019 Q3. Changing a single assumption about reserve scarcity reverses the sign of simulated Bitcoin inflation. The [stationary model's original failure](studies/fit/README.md) remains reproducible.

**[Read the household credit methods note](release/benchmark/README.md)** · Follow the same three families under four loan schedules. Reproduce the figure, investor valuations, forecast scores and sample-size calculation using only the Python standard library.

## An example that changes the conclusion

A zero-interest loan of 1,000 calls for 25 each quarter. In a specified synthetic downturn, a lender who writes off the balance after three instalments' worth of arrears collects 320. A cap and longer term recover the full 1,000. Change the conventional lender's default threshold from three to four instalments. It too recovers 1,000. This [worked example](docs/CREDIT.md) shows why repayment timing, business viability and real hardship need separate tests.

## Run the planning checks

From the project root with Python 3.11 or later, no external packages or GPU required.

```sh
python3 -B tools/plan.py check
python3 -B tools/plan.py next
python3 -B tools/plan.py show A01
python3 -B tools/oracle.py
python3 -B -m unittest discover -s tests -v
```

## First research checks

| Work | What can be verified | What remains open |
|---|---|---|
| [A01 · Study definitions](protocol/definitions/README.md) | A two-need cohort keeps rejected applicants in the denominator and allocates a short payment by creditor rank. | Legal priority in a calibrated setting and common coverage exclusions before evaluation. |
| [A02 · Canadian sources](evidence/catalog/README.md) | The inventory checks 60 monthly reference dates from the national all-items CPI series. It retains no observation values. | Member-level coverage, publication vintages and series-specific reuse rights. |
| [A03 · BeforeIT benchmark](benchmarks/beforeit/README.md) | The bundled Italy and Austria comparisons passed an independent computational replay. | Historical forecast validation and evidence for the proposed policy comparisons. |

Run A01 and A02 with Python alone. For A03 and F01, follow the [Julia environment instructions](benchmarks/beforeit/README.md).

```sh
python3 -B tools/plan.py verify A01
python3 -B tools/plan.py verify A02
python3 -B tools/plan.py verify A03
python3 -B tools/plan.py verify F01
```

Independent GPT-6.3 Astra agents [reviewed the economic definitions and data inventory](docs/REVIEWS.md) for implementation. Both found defects that have since been corrected and retested. These internal decisions leave the 2022–2025 evaluation window sealed.

The [review register](protocol/reviewed.json) records accepted tasks only. The queue lists work with satisfied prerequisites until its review passes. A passing fixture alone cannot authorize the next stage.

## Reference implementation

| Module | Reproducible check |
|---|---|
| [B01 · State](lab/state/README.md) | Round-trip a two-currency snapshot with a partial order and an exit. Reject an expired lock and information from the future. |
| [B02 · Draws](lab/draws/README.md) | Preserve a household’s random draw across a change in policy, a shuffled queue and a process restart. |
| [B03 · Ledger](lab/ledger/README.md) | Settle a loan and an interbank transfer while conserving the 100-tick monetary base. Check failed deliveries and collateral reuse. |
| [B04 · Clock](lab/clock/README.md) | Interrupt settlement and resume from the last committed quarter. Keep unpaid wages visible to both parties. |
| [C01 · Dated inputs](evidence/ingest/README.md) | Retrieve five series definitions and reconstruct two synthetic quarters using only releases available at the requested time. |
| [C02 · Household finance](evidence/finance/README.md) | Compare rates on new advances and outstanding balances. Preserve loans with unknown payment dates in the denominator. |
| [C03 · Population](evidence/population/README.md) | Build two populations with the same margins. In one, 5/12 have both secured debt and no cash buffer. In the other, none do. |
| [C04 · Forecasts](evidence/baselines/README.md) | Forecast synthetic series one and four quarters ahead. Compare 18 development-month CPI entries against six archived releases. |
| [D01 · Servicing](lab/contracts/README.md) | Reproduce the repayment reversal above and trace interest, arrears, payments and fractional remainders separately. |
| [D02 · Workout](lab/workout/README.md) | Follow an unpaid loan through cure, delayed sale, displacement and recovery. Explain how the initial allowance changes the loss still to book. |
| [D03 · Funding](lab/pool/README.md) | Distinguish a lower variable distribution from failure to meet a binding invoice. Compare the pool with custody of the same contributions. |
| [D04 · Households](lab/households/README.md) | Separate legal protection from actual deliveries. Trace a displaced household through a rental queue without losing its members from hardship totals. |
| [D05 · Cohort](studies/cohort/README.md) | Compare four contracts on the same three needs. Retain borrowers after default, denied applicants and outstanding claims at expiry. |
| [E01 · Pricing](lab/quotes/README.md) | Explore all 129 candidate rates. Recheck the winning quote against a separate set of borrower paths. |
| [E02 · Market](lab/market/README.md) | Change the pool of applicants, the available cash and the opening quotes. Distinguish a refusal from a cycle that leaves the allocation unresolved. |
| [E03 · Deposit banks](lab/bank/README.md) | Compare an internal repayment with a transfer to another bank. See why one additional tick of external lending can fail a reserve requirement. |
| [E04 · Bank runs](lab/resolution/README.md) | Follow a 30-tick withdrawal against 20 of reserves. A discounted asset sale can pay depositors while reducing equity. |
| [F01 · Production](lab/production/README.md) | Compare two firms over five quarters with BeforeIT, including labour, materials, capital and demand limits. |
| [F02 · Fiscal and rate operations](lab/policy/README.md) | Trace the lagged rate decision, funded bond bids, arrears, reserve interest and remittances. |
| [F03 · Settlement rules](lab/money/README.md) | Match Bitcoin against an otherwise identical conventional ledger. Account separately for locked balances, fees, subsidies and emergency funding. |
| [F04 · Single country](lab/country/README.md) | Reconcile the bank advance, payroll, housing starts and production. Compare the goods that households buy with the change in inventories. |
| [G01 · Canadian training and development](studies/fit/README.md) | Rebuild dated releases, reproduce the stationary failure and compare the shared model with Canadian growth and prices. The research gate stays open. |
| [G02 · Independent comparison](benchmarks/independent/README.md) | Compare the issued-currency economy to a one-asset model at small shocks and reconcile the separate two-bank credit benchmark. |
| [H01 · Uncertainty](lab/statistics/README.md) | Compare four arms per world. Measure the uncertainty that remains when no difference in breaches is observed. |
| [H02 · CPU and restart](benchmarks/speed/README.md) | Compare one process with two workers and resume after interruption. Detect a trace from a different opening balance. |
| [I01 · Durable service](lab/durables/README.md) | Follow a washer through a failure, a wait for parts and a change of owner. Check cash and delivered kilograms separately. |
| [I02 · Production and warranties](lab/products/README.md) | Compare independent and consolidated brands. Account for the unpaid warranty and missed laundry when a part is unavailable. |
| [I03 · Materials and emissions](lab/footprint/README.md) | Trace service, electricity, imported materials and waste. Calculate the extra infrastructure emissions that would offset the saving. |
| [I04 · Risk capital](lab/venture/README.md) | Compare a loan, founder savings, common and preferred shares. Trace the labour and materials a project needs before it can deliver a service. |
| [J01 · Trade](lab/trade/README.md) | With three ticks of cash and seven from exports, an importer can pay for ten of twelve units. Follow the two-tick loan that closes the gap through default and partial recovery. |
| [J02 · Currency markets](lab/regions/README.md) | Settle a two-currency auction and revalue a loan. When exchange funding is scarce, five of six goods arrive. Both common-unit controls deliver six. |
| [J03 · Adoption and exit](lab/adoption/README.md) | Distinguish a change of units from a transfer of ownership. Follow limited exchange reserves, legacy claims and households born after the switch. |

The [mortgage example](evidence/finance/README.md) shows why a delinquency rate needs a denominator. On 30 June 2019, one fictional mortgage is 90 days late and the other is 89 days late. The first loan represents **50% of loans and 25% of balances**. Removing the due date for one loan leaves a range of possible rates. The earlier and later reports show both cases.

```sh
python3 -B evidence/finance/moments.py --as-of 2019-07-08T00:00:00Z
python3 -B evidence/finance/moments.py --as-of 2019-07-20T00:00:00Z
```

To see how a revision changes the inputs available to a forecaster, run the same report with two information dates.

```sh
python3 -B evidence/ingest/quarterly.py --as-of 2016-10-01T00:00:00Z
python3 -B evidence/ingest/quarterly.py --as-of 2017-01-01T00:00:00Z
```

The first view reports synthetic Q1 GDP of CAD 100 million. The second incorporates a later correction to CAD 110 million. A suppressed unemployment month leaves the Q2 average unavailable in both views. The values in this example are invented.

Run the Python implementation checks in a virtual environment. The draw tests use NumPy's Philox generator and check its output against the published vectors.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r lab/draws/requirements.txt
sh tools/check_python.sh
```

For a short accounting demonstration, run `python -B -m tools.replay_transfers`. It generates the same 1,000 payment requests in two orders, settles them in a fixed order, and rebuilds the balances from journal entries. The synthetic example settles 634 requests. The other 366 lack sufficient funds and leave the books unchanged.

Run `python -B -m tools.replay_housing` to follow 3,000 two-person families over 60 quarters. They all apply at once. Fifty new rental units open each quarter and tenants keep their homes. Each waiting family retains 30 ticks of unspent rent per quarter. The model checks every family's balance and tenancy against its place in line, even when submissions arrive in reverse order.

The replay counts 177,000 of 360,000 person-quarters without housing. Everyone receives food, heat and transportation in this example. Housing has a quarter of the basket weight, so mean shortfall is 59/480. These totals follow from the invented supply schedule.

## What changes when a loan lasts longer?

Run `python -B -m studies.cohort` for a synthetic, fixed-price comparison. Two of three families receive financing. Following all four people for 60 quarters gives 240 person-quarters in every case.

With payments capped at 27% of earnings, extending the deadline from quarter 40 to 60 reduces outstanding face value from 73,560 to 22,240 ticks. The mean shortfall in essential services stays at 9/40. In this example, extending the loan changes the lender’s receipts without improving the household service measure.

The longer cap returns 6.325 fewer baskets to investors than leaving the subscription in custody. Investors receive distributions earlier under the loan. Giving earlier flows more weight with a 1% quarterly discount changes the difference to +4.5497 baskets. The [replay](studies/cohort/README.md) gives both calculations and shows which claims remain unpaid.

## Would the lender make the next loan?

Run `python -B -m lab.quotes`. In a separate synthetic example, a one-year loan of 100 costs 1 to service even on default. With a 90% probability of full repayment and otherwise no recovery, 12.25% is the first viable rate on a quarter-point grid. A 12% ceiling leaves the lender without an offer.

Rechecking the same 12.25% quote on a different repayment mix turns a gain of 0.025 baskets into a loss of 11.20. Repricing on that second sample would hide how the original choice performed.

Two lenders can keep changing their offers without finding a stable outcome. In one [market example](lab/market/README.md), their prices repeat every four sweeps. In another, starting with low prices and starting with high prices lead to different stable outcomes. An unresolved run has no settlement instructions. Even a stable allocation requires the lender to post the advance before the household counts as funded.

## What does the payroll loan change?

In the [six-quarter country example](lab/country/README.md), the factory starts with 240 ticks. Payroll for the planned production and construction costs 568. The bank lends in multiples of 20, so the firm draws 340, pays its workers and has 12 left before sales. In quarter five it pays 340 in principal and 17 in interest. The Treasury still ends quarter six with 424 ticks of unpaid bills. A repaid loan can coexist with serious hardship elsewhere.

Close credit before the first draw. The factory produces zero new goods in that quarter, down from nine. One worker can still build a home from two goods already in inventory. The distinction matters when tracing what credit finances.

Run `python -B -m lab.country` for the example and `python -B -m tools.check_country` for 216 pairs of scenarios. Each compares a Bitcoin label with a conventional label using identical fixed-stock rules. Equality here is a control for a change of name. The example has three households, one factory and a single standing quote. It cannot tell us how real banks would price this risk.

## Can we recover the rules from output alone?

In the [synthetic recovery exercise](studies/fit/README.md#can-six-synthetic-quarters-distinguish-the-rules), six of 27 sets of rules match the same factory output. Four still match on fresh inputs. Adding payroll and transaction prices leaves just the rules that generated the example. The first four histories have different labour availability but identical observations. Counting histories alone can overstate how much we learn from them.

Run `python -B -m studies.fit.recovery` to see the surviving combinations. This exercise assumes known shocks, exact observations and a small set of candidate rules.

The separate [one-asset economic benchmark](benchmarks/independent/README.md) reproduces how spending and output respond to a small productivity change. Its flexible-price calculation omits a nominal rule that produced an unstable inflation path. The [reduced fiat economy](benchmarks/independent/fiat/README.md) has a smaller initial response and a smaller four-quarter sum after the common 0.1% productivity shock. The ordering can change in individual quarters. With flexible pricing, the two economies disagree on the direction of the fourth-quarter change relative to steady output.

## What would erase a resource saving?

In the [synthetic resource comparison](lab/footprint/README.md), changing the washer design saves 100 kg of CO₂e at the same service level. Other spending adds back 60 kg in one example and 120 kg in another. An assumed 40 kg of additional payment infrastructure then brings the first case to break-even and the second to a 60 kg increase.

These numbers come from invented electricity use, spending and emissions factors. They illustrate how to account for the difference. They cannot rank actual monetary systems. A missing part that cuts a household's laundry service also blocks a saving claim, even if the total kilograms delivered to all households stay the same.

Run `python -B -m lab.footprint` to check the separate contributions.

## What is still missing

The [review log](docs/REVIEWS.md) records 35 of the 42 work items as passed. The first cohort assumes that investors subscribe. The country replay finances a producer. The next model needs separate household and investment demand, sustained production growth and competing mortgage offers under fiat policy. Borrower evidence on excluded applicants, arrears and hardship remains missing. The [delivery plan](docs/exec-plans/completed/fiat-and-history.md) explains the test limits and next steps.

## Reading guide

| Question | Where to look |
|---|---|
| What counts as better for humanity? | [Welfare, institutions and falsifiers](docs/RESEARCH.md) |
| How do money, governments and trade work? | [Balance sheets, policy, transition and exit](docs/INSTITUTIONS.md) |
| Can lenders afford flexible repayment? | [Credit, banks and risk capital](docs/CREDIT.md) |
| Will goods last longer and use fewer resources? | [Households, housing, manufacturers and lifecycle accounting](docs/REAL-ECONOMY.md) |
| What has already been modelled? | [Pinned upstream baseline and independent comparisons](docs/UPSTREAM.md) |
| Where will observations come from? | [Public data, coverage and identification](docs/EVIDENCE.md) |
| What would justify a conclusion? | [Statistical design and precision](docs/INFERENCE.md) and [draft settings](protocol/study.json) |
| How will code be delivered and checked? | [Implementation](docs/ENGINEERING.md), [reproducibility and scaling](docs/COMPUTE.md), [work items](protocol/work.json) |
| How might we explain it? | [Six-minute storyboard](docs/EXPLAINER.md) |

The design uses Canadian evidence as a starting point and an unmodified Italian model as a separate benchmark. A mature single-currency union, a changeover and the existing multi-currency world are different comparisons. Costs of living, exclusion, conflict over losses, adaptation, energy, market power and uncertainty stay visible throughout.

**Reuse status.** No blanket project licence has been selected for this planning draft. Upstream software and data remain subject to their own terms. No external codebase or raw dataset is bundled.
