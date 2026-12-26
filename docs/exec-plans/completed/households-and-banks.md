# Household services, credit and settlement

## Starting point

At c44b228 the register contains 16 accepted tasks. The D04 and E03 acceptance commands fail because their test modules are absent. The first objective is to preserve people and payments through displacement and settlement. The next is a reproducible comparison of contracts under fixed prices and explicit funding assumptions.

## Sequence

1. Build D04 and E03 in separate worktrees. Check the household denominator, required work, cash priorities, reserve settlement, equity and funding limits independently.
2. Once their prerequisites have passed, join household and pool histories for D05, model durable services in I01, and add bank resolution and fiscal operations in E04 and F02. Test exposures that change hands across modules.
3. Follow the [work register](../../../protocol/work.json) for the research note, pricing, settlement rules and later work. Record each accepted revision and any limits in the [review log](../../REVIEWS.md). Leave blocked dependencies visible.

## Acceptance and recovery

Use small synthetic CPU cases. Each builder and independent reviewer uses the named task acceptance command. The integration owner checks changes, runs affected tasks and regressions in clean exports and maintains the register. Any material change to a prerequisite reopens its dependent reviews. Restart from the register and the next-task command in the README.

No empirical validation, confirmation sample or release is authorized by a passing software check. Preserve missing sources, economic failures and denied needs. Before delivery check the full Python suite, both Julia bridges, the publication diff and hosted checks.

## First measurements

D04 and E03 passed independent economic and accounting checks. The housing demonstration at e340c55 keeps all 360,000 person-quarters. Run `python -B -m tools.replay_housing` after installing the README dependencies. An independent reviewer reproduced the default totals and tested 45 alternative combinations. The default run took about 3.3 seconds locally with Python 3.12.16 and one process.

A separate integration check started two banks with 30,000 reserve ticks each and 3,000 alternating depositors holding 10 ticks each. Every quarter each household paid the next in a ring, alternating between one and two ticks, with opposite amounts for even and odd households. For all 60 quarters the two banks' equity stayed at 15,000 each. Their reserves moved apart by 1,500 apiece and returned to opening levels every other quarter. The 180,000 instructions took 8.2 seconds in one order and 9.5 seconds in reverse order. Both runs produced the same journal.

These are single-process observations for isolated operations on synthetic inputs. The complete model also needs production, pricing simulations, distributions, checkpoint I/O and independent worlds. Measure them together before projecting costs.

## Integration decisions

The [draft methods note](../../../release/benchmark/README.md) reports the four schedules, retained denials and investor valuations. A fresh replay by an independent reviewer reproduced the exhibits. Discounting changes the sign of the investor comparison. The assumed subscription and the separate price experiment must stay distinct. The first viable quote in that experiment lost 11.20 baskets when checked on a second repayment mix.

After the first integration, an unresolved credit auction could still show a tentative allocation and a deferred public bill could block unrelated transfers. The repaired paths retain auction diagnostics without new positions and check the payment destination before booking the liability. A further review reproduced the failures on the old revision and verified both corrections across the affected policy branches.

The country replay joins a bank advance to actual payroll. A factory without materials or finished goods could borrow for an impossible build. A factory with a kit but no raw materials could miss a feasible assembly loan. The corrected decision checks physical inputs and actual labour demand before seeking funds. The [paired checks](../../../tools/check_country.py) detect both errors when reintroduced. They cover 216 combinations of labour availability, stocks, credit, opening cash and bond bids. The cases share a three-household fixture and carry no statistical weight.

## After the country replay

The [CPU profile](../../../benchmarks/speed/README.md) measures four synthetic pairs. Five warmed runs per mode gave medians of 0.135 seconds for one process and 0.080 for two workers. The two-worker run used about 143 MiB of observed peak resident memory across processes versus 53 MiB serially. Serial was faster from a cold start. The largest rental-queue check used 2,133 households. A change to 2,139 households missed both tolerances because of the rule for rounding rental slots. These results cannot size a 60-quarter policy comparison.

The [recovery exercise](../../../studies/fit/README.md) accounts for the distinction between repeated observations and repeated shocks. Several rules on a finite grid produced identical factory output even after changing the inputs. The synthetic exercise has its own tests. G01 still needs comparable fiat behaviour, admissible Canadian training vintages, measured uncertainties, competing structures and a full identification analysis.

The warranty, project finance and bilateral settlement modules each reconcile a small market. They use separate budgets and explicit resource limits. Their outputs cannot be added to the country's GDP without replacing the corresponding production, ownership and payment flows.

## Outcome

The register grew from 16 to 34 internal passes. The remaining eight tasks are G01–03, H03–04, I05, J04 and K02. The [isolated HANK replay](../../../benchmarks/independent/README.md) reproduced the short-run responses in a separate environment. Applying the original nominal rule to the flexible-price real allocation produced an unstable path. Keep this failure visible until the models share comparable policy rules and steady states.

The [resource ledger](../../../lab/footprint/README.md) reconciles the two-quarter product window. A machine still installed at the end carries future obligations and waste. The [regional exercise](../../../lab/regions/README.md) uses a synthetic input-output vintage. The [adoption study](../../../lab/adoption/README.md) retains the effects of reserve exhaustion and private promises after policy exit. These exercises support software checks. Longer replacement cycles, household validation and a credible empirical baseline remain necessary.

## Delivery forecast

Each implementation review here covers software and synthetic economics. The [register](../../../protocol/reviewed.json) records the specific passing revisions. The [review log](../../REVIEWS.md) distinguishes reviewed modules from narrower preparations for historical fit and model comparison.

A useful next milestone is one fiat country that can keep producing, respond to a small common productivity shock and generate household credit outcomes on the same definitions as the candidate observations. The current country spends a finite inventory of materials, takes whole-number productivity inputs and finances factory payroll. A manufacturer repaying its bank cannot stand in for measured household mortgage delinquency.

Plan for three to six implementation and review cycles for the next coupled comparison. This interval allows one or two passes apiece for replenishing production and small shocks, linking the fiat policy and fiscal books, and matching the household and independent-model responses. Several first passes in this delivery needed another review once settlement and information boundaries interacted. The estimate assumes the same small CPU fixtures and independent reviewers. Empirical acquisition and model rejection can extend it.

Historical validation has no reliable completion date yet. It needs release-dated training observations, matched definitions, measurement tolerances and alternative specifications. Leave the historical challenge sealed until the forecast rules and acceptance criteria are frozen. A confirmation sample also requires the 60-quarter mortgage comparison with voluntary funding, bounded valuations, disjoint development worlds and a measured cost and precision check. The small CPU profile cannot supply that budget.
