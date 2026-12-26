# Choosing and reproducing the economic baseline

## Decision

Use [BeforeIT.jl v0.6.0](https://github.com/bancaditalia/BeforeIT.jl/releases/tag/v0.6.0) as the primary **real-economy reference**. Run it unchanged in a separate Julia environment. Reuse its quarterly timing, sector relationships, production constraints and hiring logic where comparison tests support them. Give the experiment its own financial accounts, contract book, durable goods and interregional settlement. Keep an unmodified reference available after every change.

This distinction matters for interpretation. A conventional economy and a Bitcoin economy running on two different engines would confound currency with every other engineering choice. Compare monetary regimes **inside the same experimental engine**. Use the upstream model to measure how far that engine departs from a published starting point.

[Poledna et al. (2023)](https://doi.org/10.1016/j.euroecorev.2022.104306) report competitive forecasting performance in a small open economy with heterogeneous firms and households. [An Italy and Austria study (2025)](https://doi.org/10.1016/j.econmod.2025.107046) found that increasing agent counts did not improve forecast accuracy in its tests. Neither study validates decades of adaptation to a new global currency. Budget for repeated trials and alternative behavioural rules before increasing population size.

**Evidence status.** The [bundled replication](../benchmarks/beforeit/README.md) now records the separate Italy and Austria checks. The original design review checked the release tag against the [commit](https://github.com/bancaditalia/BeforeIT.jl/commit/f1fea1d4e6ab02f9240074895557207392f2a470), inspected the source and read the published examples. The commands below describe the initial example. Use the linked runner and its locked dependencies for the reproducible comparison.

## First replication on a CPU

Use an empty disposable directory, Julia 1.10.11 to match the documentation build, a clean depot and one Julia thread. The [package metadata](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/Project.toml) identify version 0.6.0 and the package UUID. The source commit is fixed below. The first package resolution still depends on the registry and installed platform. Retain the resolved project and manifest with the run, including the test environment when available.

```sh
export JULIA_DEPOT_PATH="$PWD/.julia-depot"
export OPENBLAS_NUM_THREADS=1
julia --startup-file=no --threads=1 --project=. -e '
    import Pkg
    Pkg.add(Pkg.PackageSpec(url="https://github.com/bancaditalia/BeforeIT.jl",
        rev="f1fea1d4e6ab02f9240074895557207392f2a470"))
    Pkg.status(mode=Pkg.PKGMODE_MANIFEST)
'
```

For the first check, save the following as `replicate.jl` in that directory. Run `julia --startup-file=no --threads=1 --project=. replicate.jl` twice in separate processes. Retain the output, source and input file digests, runtime, platform and thread settings.

```julia
import BeforeIT as Bit
using Random

function reference_run(seed)
    Random.seed!(seed)
    input = deepcopy(Bit.ITALY2010Q1)
    m = Bit.Model(input.parameters, input.initial_conditions)
    @assert m.prop.H == 29916
    d = m.data
    n0 = length(d.real_gdp)
    @assert n0 == 1
    Bit.run!(m, 50; parallel=false)
    @assert length(d.real_gdp) == n0 + 50
    @assert all(isfinite, d.real_gdp)
    for t in (n0 + 1):length(d.real_gdp)
        expenditure = d.nominal_household_consumption[t] +
            d.nominal_government_consumption[t] + d.nominal_capitalformation[t] +
            d.nominal_exports[t] - d.nominal_imports[t]
        @assert isapprox(d.nominal_gdp[t], expenditure; rtol=1e-9, atol=1e-8)
        println(join((t - n0, d.real_gdp[t], d.nominal_gdp[t], expenditure), ","))
    end
end

reference_run(1729)
```

The [constructor](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/model_init/agents.jl#L402) records the initial state. [run!](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/one_simulation.jl#L23) calls the step and data collection routines each quarter. Calling the step routine alone requires explicit collection. The expenditure check uses [total capital formation including inventory changes](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/utils/data.jl#L179). Its thresholds are proposed diagnostics for floating-point national accounts. Investigate a failed quarter before proceeding. The experimental settlement ledger should reconcile exactly in its integer unit.

### Acceptance checks

1. **Reference replay.** Compare full serial trajectories on the same machine and manifest. Investigate the first differing quarter, randomness, numeric settings and data vintage. Run `import Pkg; Pkg.test("BeforeIT")` in a separate Julia session. The [test suite](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/test/runtests.jl) includes network-dependent [Zenodo tests](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/test/utils/zenodo_calibration.jl). Report blocked checks individually.
2. **Independent implementation check.** The [deterministic Austria comparison](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/test/deterministic/deterministic_ouput_t1_t5.jl) tests against stored MATLAB outputs at one and five steps with special deterministic setup. Reproduce its field selection and tolerances. A stochastic Italy run cannot be compared directly to these fixtures. Check the [income, expenditure and balance-sheet identities](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/test/accounting_identities.jl) period by period so errors cannot cancel across time.
3. **Performance reference.** The [timing example](https://bancaditalia.github.io/BeforeIT.jl/stable/examples/multithreading_speedup.html) reports 29,916 household agents including owners and 50 steps in 4.55 seconds serial and 2.24 seconds with two threads. Repeat the [timing procedure](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/examples/multithreading_speedup.jl) with each path warmed separately, fresh models, output disabled and at least five timed trials per mode. Record median, range and peak resident memory. Julia's printed allocation totals measure cumulative allocations. These timings give no reliable GPU speedup estimate.
4. **External validity.** Freeze a historical calibration window and score multiple held-out forecast origins against a simple autoregression using identical information sets and horizons. Compare errors for real GDP, consumption, investment, imports and inflation plus interval coverage. Separate revised-data backtests from true real-time forecasts. Keep mortgage delinquency, product survival and repair choice as additional validation targets for the extensions.

## Which assumptions travel

The [quarterly sequence](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/one_step.jl#L29) handles insolvent firms first, updates expectations and rates, allocates credit before hiring, produces goods, matches orders and closes accounts. Its shock callback occurs after the policy rate is set and before bank pricing. A shock to sales, a missed mortgage payment and a bank run act at different points. Specify what each agent knows before each decision.

| Inspected upstream rule | Treatment in the experiment |
|---|---|
| [Firms](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/agent_actions/firms.jl#L62) scale prior demand by expected growth and adjust prices using input costs and expected inflation. [Production](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/agent_actions/firms.jl#L183) is limited by demand, labour, capital and materials. | Preserve these equations as a first benchmark. Reproduce one-firm binding constraints by hand. Compare alternative price adjustment and investment rules before attributing persistent unemployment to money. |
| [Households](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/agent_actions/households.jl#L87) budget fixed shares of expected disposable income. [Balances](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/agent_actions/households.jl#L179) may go negative and then incur interest. | Model liquidity, explicit overdraft approval, saving and deferral. Split durable purchases out of the existing consumption budget to avoid double counting. Track service delivered, breakdown, downtime, repair and replacement separately. |
| The [central bank](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/agent_actions/central_bank.jl#L13) uses an area-wide Taylor rule with a zero floor. The [bank](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/agent_actions/bank.jl#L85) adds a markup. | Keep a policy-rule comparator. Give every regime the same underwriting model. Let funding, expected losses, liquidity, competition and holding the settlement asset affect private offers. Setting the policy rate to zero would leave the upstream pricing rule intact. |
| [Firm credit](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/markets/search_and_matching_credit.jl#L13) depends on shuffled application order, collateral headroom and aggregate bank capital. [Outstanding loans](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/agent_actions/firms.jl#L365) decay at a common repayment rate. | Reproduce the caps on a two-borrower test, reverse application order and report rationing. Replace pooled repayment with lender and borrower contract records. Reconcile disbursement, interest, amortization, recoveries and write-offs. |
| [Insolvency and bank balances](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/agent_actions/bank.jl#L128) reset firms with both negative deposits and negative equity against bank equity. The bank's net position is calculated as a residual. [Public deficits](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/agent_actions/government.jl#L90) add to government debt. | Trace actual funding and loss bearers. Track bank capital and liquid reserves separately. Specify what happens when no buyer funds new government debt or a lender cannot settle. A residual cannot supply scarce reserves. |
| [External trade](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/agent_actions/rotw.jl#L13) uses aggregate stochastic processes. The [multi-country example](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/examples/analysis/tabs/simulate_and_create_tables_multicountry.jl#L43) loops over separate forecasts. | Couple regional orders, quantities, inventories, payments and credit claims explicitly. Remove the corresponding external demand once a partner is simulated. Record transport margins, taxes and timing separately so reciprocal flows reconcile. |

The [consumer contract tutorial](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/examples/single_agents.jl#L99) illustrates method extension. It adjusts the worker's income variable directly and omits a lender posting. Copying that example would conflate loan proceeds with earnings. Use a separate journal for the financial experiment.

Start with an adapter that exports configuration, initial state and clocked aggregates. Add a trace for a small sample of firms and households. For each reused equation, compare a deterministic microcase and a distribution of outcomes on common inputs. For intentionally changed rules, document the predicted first divergence and test it. If the experimental clock is monthly, convert rates by compounding, map quarterly failure probabilities to monthly conditional hazards under a stated survival assumption, sum flows and compare end-quarter stocks. Check whether extra decision opportunities change the results.

### When the order of firms matters

In BeforeIT v0.6.0, [desired investment and employment](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/agent_actions/firms.jl#L15-L25) use Julia’s `min` on two full vectors. It selects one vector by comparing elements in order. The material order and the [production constraint](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/agent_actions/firms.jl#L183-L185) apply the minimum separately to each firm.

For two synthetic firms, take demand of 8 and 8, capital capacity of 15 and 6, and labour productivity of 2 and 2.5. The table always reports headcounts in firm-ID order. Each row changes only the order supplied to the equations.

| Input order | Upstream hiring targets | Targets using individual capacity limits |
|---|---|---|
| Firm 1 then firm 2 | 4, 3 | 4, 2 |
| Firm 2 then firm 1 | 8, 2 | 4, 2 |

This difference concerns desired staffing. The five-quarter example has no free worker at the second quarter’s hiring step, so employment remains 3 and 2 under either target rule there. Retain the declared order for exact replication. Changing the planning equation is a separate model comparison. Neither policy arm should gain an advantage from an incidental change in row order.

## Calibration and fallback

The [bundled initial states](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/utils/standard_params_initial_conditions.jl) cover Austria, Italy and a steady-state case. Reproducing the Italy 2010 Q1 benchmark needs no external country calibration after installing the package. For a second test follow the [prediction example](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/examples/prediction_pipeline.jl#L23) using the bundled calibration, 31 March 2014 and scale 0.0001. This deliberately changes the population scale.

The [calibrator](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/utils/calibration.jl#L155) combines structural accounts, FIGARO input-output tables, domestic time series and area aggregates. It selects annual inputs using the calibration year capped at the available maximum. For an honest forecast, verify which annual tables were actually available on the forecast date. Check for revised series and look-ahead from whole-year tables.

- **If external downloads fail**, preserve the bundled benchmark and label missing regional data. The [country loader](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/utils/standard_calibration_data.jl#L32) lists 27 EU countries. Canada requires separate calibration. Cache verified originals outside the repository. The country example warns of [output directory deletion](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/examples/analysis/tabs/simulate_and_create_tables_multicountry.jl#L36), so isolate each run.
- **If only aggregates are available**, build synthetic household populations matched to published marginals. Stress alternative relationships between income, liquid wealth and leverage. Keep the resulting uncertainty visible.
- **If the package or its bundled data are unavailable**, proceed with hand-balanced synthetic regions and a tiny loan book. Demonstrate settlement, default and reciprocal trade. Defer claims of empirical calibration and upstream equivalence.

## Independent economic checks

- **Production networks.** The [DEPLOYERS preprint](https://arxiv.org/abs/2409.04876) describes 46 country accounts and 64 sectors linked through trade and transfers. Use that design and [FIGARO](https://joint-research-centre.ec.europa.eu/scientific-activities/trade-and-industrial-policy-analysis/macroeconomic-statistics/figaro-tables_en) to test a bilateral input shortage. Check that a pure internal transfer leaves world settlement balances unchanged. The preprint establishes a design precedent only.
- **Household heterogeneity.** [CANVAS](https://www.bankofcanada.ca/2022/12/staff-working-paper-2022-51/) motivates an alternative specification of consumption, price formation and production networks. The [BeforeIT example](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/examples/CANVAS_extension.jl#L4) implements selected behaviours on Italian inputs. Treat Canadian microdata calibration as a separate exercise.
- **Savings and monetary transmission.** Use the [sequence-space Jacobian method](https://doi.org/10.3982/ECTA17434) and [one-asset heterogeneous-agent New Keynesian example](https://github.com/shade-econ/sequence-jacobian/blob/eb4ac4c3157357a4cacbea4b5a7a281f5b48cab9/src/sequence_jacobian/examples/hank.py) to compare consumption and output responses to a small productivity shock around a matched fiat steady state. Record asset supply, borrowing limits, fiscal adjustment, anticipation and shock units. Linear responses near equilibrium give little evidence about large defaults or runs.
- **Mortgages.** Recreate the [Bank of England loan-to-income and loan-to-value experiments](https://www.bankofengland.co.uk/working-paper/2022/heterogeneous-effects-and-spillovers-of-macroprudential-policy-in-model-of-uk-housing-market) on first-time buyers and renters. The Oxford [payment routine](https://github.com/INET-Complexity/housing-model/blob/4e89f5e277cdba4b4ef0c08254e5731e19bd51c3/src/main/java/housing/MortgageAgreement.java#L36) updates the schedule without transferring assets itself. Its [bankruptcy shortcut](https://github.com/INET-Complexity/housing-model/blob/4e89f5e277cdba4b4ef0c08254e5731e19bd51c3/src/main/java/housing/Household.java#L104) resets a negative balance to one. Use independent loss accounting and test multi-bank exposure against the [stock-flow consistent benchmark](https://doi.org/10.1016/j.jedc.2016.06.001).
- **Durability.** A [washer survey model](https://doi.org/10.1016/0167-4870(91)90020-T) separates repair and disposal incentives. Compare simulated outcomes by component against [repair-centre diagnoses](https://www.sciencedirect.com/science/article/pii/S0959652619300514). A repair-centre sample excludes many owners who discard appliances immediately. Estimate failure incidence separately and vary selection into repair.

## Reuse and publication boundary

The [v0.6.0 licence](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/LICENSE) is Apache-2.0. The release notes record a change from AGPLv3. Prefer a pinned dependency to a fork. For any later redistribution of upstream work, follow [section 4](https://www.apache.org/licenses/LICENSE-2.0) including the licence copy, prominent modification notices, relevant attribution and any applicable NOTICE material. Audit history and embedded files before publishing a fork. The separate [CalibrateBeforeIT.jl licence](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/blob/66a442a01763d4b1a860d85441df26e1270ff972/LICENSE) is GNU AGPL version 3. Review its distribution and network-use terms before incorporating code or hosting a modified version.

Keep upstream datasets, cached inputs and binary fixtures external. Maintain a source register with publisher, table, edition, access date, transformation, checksum, permitted uses and required acknowledgments. The [Zenodo record](https://zenodo.org/records/18698434) is identified by upstream code. Its redistribution terms remain unverified here. [Eurostat's reuse notice](https://ec.europa.eu/eurostat/help/copyright-notice) includes commercial reuse restrictions for certain countries and sources, and requirements for modified data. Check specific tables before releasing a dataset or monetized visual. Publish retrieval instructions and original synthetic test cases wherever rights remain unclear.
