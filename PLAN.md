# Research and delivery plan

**Draft 0.1 • 26 December 2026**

**Project** · Monetary Standards Lab

**Primary question** · Under what conditions would a Bitcoin standard leave people better or worse off than feasible fiat systems?

## Canadian release decisions

The [news and contraction studies](studies/fit/direction/README.md) compare matched dates, investment exposure, sectors and overlapping tariff episodes. Retain the prospective registers, check dates against real publications and score outcomes without moving the original forecasts. Do not promote rules on these historical results alone.

## Growth and market expectations

[Canadian release studies](studies/fit/pulse/README.md) compare quarterly GDP estimates at different stages, forecast surprises, external transmission, economic transitions and subsequent asset returns. Preserve the annual call. Grade first releases and revisions separately, retain all investment comparisons and wait for new outcomes before adopting a rule.

## Execution and release timing

[Spending and release tests](studies/fit/execution/README.md) cover budget changes, local and federal seasonality, restrictions on unused authority and private commitments. The pre-registered comparison will measure the value of the provincial release for four previous quarterly growth estimates. Preserve the original issued forecast and grade the annual target separately. No change to calibration or to the paused monetary comparison.

## What would make this worth doing?

A useful result could be a boundary. For instance, when wage stickiness, loan maturity and bank liquidity cross particular values, a productivity-driven decline in prices might turn from a gain in purchasing power into a housing crisis. Locating such a boundary, documenting uncertainty about whether real economies sit near it, and testing institutions that move it would be informative even without a universal ranking.

Start with a narrower question whose answer has an observable counterpart. **Can contracts that shift payments away from bad income years protect households while still attracting voluntary funding?** Trace a dollar of relief to the household, the lender, the next borrower and any insurer. Only then ask whether the answer depends on the monetary standard. In parallel measure consumption in units of service. A washer lasting longer, a household doing less laundry because it is broke and a family buying access to a shared machine can all reduce new sales.

The project has three possible early papers and one synthesis.

| Output | Minimum evidence | Honest fallback |
|---|---|---|
| A. Dated borrower and lender benchmark | Public Canadian data pipeline, definitions, missingness and reproducible loan examples | Report coverage gaps and mechanical breakpoints |
| B. Pricing household insurance | Endogenous funding, competing contracts, independent validation and paired risk estimates | Conditional break-even curves, including no supply |
| C. Product longevity and innovation | Installed stock, service and material balances, market structure, funding and meaningful comparison policies | Identify the combinations of usage, energy and repair costs that reverse the ranking |
| D. Monetary standards | Replicated macro benchmark, within-engine contrasts, multiple credible structures, transition and geographical evidence | State which groups and assumptions produce different rankings and which outcomes remain unknown |

**No promise of identification.** Historical data constrain a subset of mechanisms. A large number of worlds reduces simulation noise around the chosen model. It does not make untested behaviour during a permanent change of regime any more likely to be correct. The project should be able to end with a narrower paper without abandoning scientific standards.

## Bitcoin experiments at PR #17

[PR #17](https://github.com/matthabermehl/monetary-standards-lab/pull/17) preserves the [last matched versions of fiat, Bitcoin and the fixed-base control](https://github.com/matthabermehl/monetary-standards-lab/tree/081fc4cb828360592f22f0425e992b7b4879cbe5/studies/fit/housing). Both fiat calibrations passed the training checks, yet [growth was too fast in 2015–19 and residential investment moved in the wrong direction in 2014–16](studies/fit/housing/README.md). Canadian historical validation (G01) remains open. Treat the Bitcoin results as exploratory, including the experiments on [property demand](studies/fit/housing/investors.md) and [mortgage debt](studies/fit/housing/wealth.md).

From PR #17 onward, prioritize the Canadian fiat backtest. Pause new Bitcoin experiments while improving fiat. Record any changes to shared economic mechanisms, data or measurement that Bitcoin and the control still need. Do not compare a revised fiat run with saved Bitcoin results.

The [fiscal follow-up](studies/fit/fiscal/README.md) separates issuer budgets and opening liabilities, taxes, EI, CAD portfolio balances, private project admission, delivery and bank collateral. The historical calibration still fails. Preserve these distinctions and the observed timing conventions when bringing both fixed-base arms up to date. Common resource constraints, holder cash and rollover need corresponding tests. Central-bank reserve creation remains specific to fiat. In that reference, import use is a measurement exercise only.

The [rolling validation study](studies/fit/rolling/README.md) preserves that long run and adds repeated Canadian starts, dated Bank of Canada and statistical comparisons, a separate public finance replay, funded business imports, income and US linkages, ten-province construction and resource flows, and an expectations experiment. The recalibrated national model combines business imports and external demand. Its training checks still fail. Keep the separate fiscal and regional tests visible until their cash, investment and production feedbacks can be reconciled. The next identification test needs dated investment commitments and imports by buyer. Preserve the current comparison and the untouched evaluation period.

The [disclosure study](studies/fit/disclosure/README.md) separates release timing and expected revisions from one-year growth. Compare new revisions by release calendar and record the annual headline before the Q3 update. Preserve the first calls. Political timing, announcements, survey language and company commentary remain research inputs only. The earlier exposures and outstanding calibration requirements still apply.

The [annual forecast follow-up](studies/fit/signals/README.md) used the 2020 stress issues and 2022–24 evaluation issues for overlapping annual outcomes through 2025 Q4. Treat shared annual macroeconomic outcomes as exposed. Preserve the pre-score rules, keep the population scenario separate and compare new first estimates with subsequent revisions. Before any formal credit test, account for this exposure in its design. The outstanding calibration and credit gates remain open.

The [year-ahead study](studies/fit/yearahead/README.md) compares a simple dated forecast, corrections based on local execution and industry releases, and new five-step rolling simulations. It preserves the uninterrupted model separately. Annual GDP growth and changes in that growth rate tell different stories. Keep the simple forecast, the signed change in projected growth and the separate investment warning fixed for a prospective test. Before drawing conclusions, check new first releases, revised outcomes and coverage of the error ranges. Historical validation remains open.

Before resuming comparisons, review the Canadian backtest, bring the shared parts of all three models to the same level of detail and rerun them on matched inputs and draws. Retain failures and check that Bitcoin and its identical fixed-base control still agree. A successful fiat backtest alone cannot validate a Bitcoin counterfactual.

The [fiat public economy study](studies/fit/public/README.md) adds market and public labour boundaries, public services and capital cohorts, fiscal transfers, asset-specific project screens, foreign trade and settlement, a broader consumer price signal, and contemporaneous worker denominators. Before a monetary comparison, port these shared decisions, accounting rules, measurements and tests to both fixed-base arms. Design an explicit fixed-base fiscal funding rule and external settlement counterpart. A federal central-bank allotment that creates reserves belongs to the Canadian fiat mechanism. Recalibrate, rerun and check label equivalence before making any comparison.

## Prerequisites and order

See [the protocol](docs/RESEARCH.md) for the contrasts, [the machine-readable study](protocol/study.json) for proposed H1 decisions, and [the work register](protocol/work.json) for the exact prerequisites. Lettered stages group tasks by subject. Follow task dependencies for parallel work. Completion of one isolated test never licenses a broader empirical claim.

```mermaid
flowchart TD
    A["Definitions and source audit"] --> C["Canadian evidence"]
    A --> B["Ledgers and clock"]
    U["Upstream replay"] --> F["Monetary economy"]
    B --> D["Household and fund"]
    C --> D
    D --> E["Offers and banks"]
    E --> F
    C --> G["Validation"]
    F --> G
    G --> H["Registered credit study"]
    F --> I["Goods and investment"]
    F --> J["Trade and transition"]
    I --> T["Stress and adaptation"]
    J --> T
    D --> K["Early methods note"]
    C --> K
    H --> R["Scoped synthesis"]
    T --> R
    K --> R
```

## The first two weeks

These are scheduling targets for a concentrated effort with concurrent workers. A review bottleneck, data-access problem or economic contradiction changes the forecast. Use elapsed measurements from the first three tasks and the first journal before committing to a throughput target. There is no reliable conversion from a model name or subscription to finished, verified research.

| Window | Concurrent work | Demonstrable outcome and decision |
|---|---|---|
| Days 1–2 | A01 definitions, A02 rights and metadata, A03 separate Julia replay. Then open B01 and C01 as eligible | Lock the evidence split, identify missing sources, replay baseline or document exact blocker. No need for accelerator time |
| Days 3–4 | B02–04 clock and books, C01–03 public inputs, D01 plus independent schedule review | Trace a single loan and an intentionally failed settlement to the tick. Inspect as-of release behaviour |
| Days 5–7 | D02–05 recovery and committed pool, C04 forecasts, H01 inference on synthetic arrays | Reproduce the threshold reversal, first distribution chart and coverage report. Stop for missing cash, look-ahead or denominator drift |
| Days 8–10 | E01 pricing, E03 bank balance sheet and K01 early replication, followed by E02/E04 where possible | Find a viable price and a no-offer case. Trace an unpaid withdrawal to a named creditor. Re-estimate effort using observed review burden |
| Days 11–14 | Finish the narrow note, reproduce it in a new checkout, adversarial review, demonstrate F01 or I01 if ready | Release candidate for A with limitations. Stretch goal is a priced, small economy and an external replication trace. Do not spend these days on an unvalidated world-scale sweep |

**Timebox discipline.** If behind, keep a correct closed cohort, a data-availability audit, one counterexample and reproducible scripts. Defer speed work, aggregate visualizations and additional policy menus. If ahead, pursue independent verification and harder identification tests first. Rate-limit future scope from accepted tasks per day, blocked time and review errors, keeping at least one reviewer free. Record the forecast as an interval with its assumptions. Reforecast the remaining critical path after B, E and G. Reserve confirmation compute only after H03's cost check. A real gap in identification may require new evidence and has no defensible fixed completion date.

## Stage contracts

### A · Definitions, prior work and baseline

Read [upstream selection](docs/UPSTREAM.md) and [evidence](docs/EVIDENCE.md). A reference forecast, a successful code replication and a credible policy counterfactual are different achievements. Reproduce the pinned unmodified Italy example, deterministic Austrian checks and bookkeeping in a separate environment. Keep the small Python engine auditable. Add an adapter at the boundary, with explicit documented changes to each imported assumption.

**Gate** · Reconcile every benchmark used. Record retrieval failures separately. If the upstream path fails, continue the independent loan and evidence work, repair the pin or choose another comparator in an amended design. No claim of reproducing published forecasts on the strength of a runnable example. Propose a personal-account fork only when a concrete change cannot be implemented through an adapter. Record exact base, upstream terms, minimal patch, diff tests and a maintenance plan first.

### B · Auditable simulation kernel

Implement [engineering contracts](docs/ENGINEERING.md). Start with exact integer accounting, a single price, two agents, one transaction and a deterministic schedule. Add actors only with a unit test for the new flow. Settle, fail, retry and exit without duplicating or destroying wealth. Prove noninterference of random draws and test crash recovery.

**Gate** · Inject a duplicate claim, a future signal and an out-of-order payment. All must be caught. The model must distinguish insolvency from insufficient liquidity and a cancelled order from a delivered service. Require zero unexplained financial ticks. An empty market is a legitimate state.

### C · Real observations before calibration

Publish the retrieval manifests, supported core data table, synthetic replacements for unavailable microdata and reference forecast functions. Fit nothing on the historical evaluation window. Build a table of observed constraints and unknowns. Include joint dependence among earnings risk, liquidity, housing collateral and debt.

**Gate** · Recreate publisher values at sample dates, reconstruct ratios from components and remove a late-release observation without changing the past. If household joint data are absent, show bounds under alternate dependence. Do not represent a simulated cross section as observations. Reserve the empirical validation language for measurements actually matched.

### D · Loan and service mechanics without macro feedback

Use [the credit laboratory](docs/CREDIT.md). Start with the 25% deterministic hand-check. The research contract uses 27%, reprices, and measures actual service hardship. Distinguish an allowed deferral from arrears, expiration from default, and losses from the timing of payments. Use a 40-quarter fixed-rate conventional reference and a 40-quarter schedule with up to 20 extra quarters on the flexible arm. Also give the conventional loan extra time and remove the cap extension independently. These are deliberate experimental lengths. Benchmark realistic longer amortization and reset terms separately before discussing mortgages generally.

**Gate** · Reproduce the entire cash trace independently. Test the case in which protection mechanically eliminates any shortfall effect. Include no earnings rebound, prolonged illness-like earnings loss, falling collateral and a rejected buyer with no available rental. An interest-bearing contract that can never amortize under a plausible income path must be rejected, explicitly subsidized, loss-priced or replaced.

### E · Pricing, funding and bank failure

Make investor participation and origination endogenous. Let investors value liquidity, compare competing opportunities and reject the borrower. Run fixed-price, equal-value and market-price alternatives. Test indexed balances, capped payments, income shares, pooled regional insurance, risk-bearing equity and revenues linked to equipment performance. Characterize the gains from misreporting income, avoiding repayment or selecting the riskiest offer.

**Gate** · Demonstrate selection reversing a price increase, or document its absence on a declared search grid. Report nonconvergence. Confirm a bank can create deposits and still run out of settlement funds. A liquidity insurer must pay from a named balance sheet. The credit study can stop here with a conditional partial-equilibrium paper. It cannot yet compare monetary standards.

### F · Macro feedback and monetary regimes

Implement [the shared clock, issuer rules and transition cases](docs/INSTITUTIONS.md). Close payroll, hiring, production, prices, taxes, housing, credit and settlement. Test the fixed-stock conventional twin K before assigning any special role to Bitcoin. Keep the uniform expansion control T distinct from inflation targeting. Allow fiat central bankers to succeed and make mistakes. Give both regimes credible and deliberately weak institutions. Explicitly model the extra resource cost of settlement and the cost of emergency funds.

**Gate** · Identical policies with different labels yield identical traces. A unit rescaling leaves real outcomes unchanged. Deviations from the upstream reference have a traceable first cause. Report intended and realized rates, money, velocity, prices, real service, fiscal solvency and the distribution of losses. Verify stationarity where asserted by doubling warm-up and changing initial stocks. Keep history-dependent transitions as such.

### G · External challenge

Follow [the validation rules](docs/INFERENCE.md). Estimate an admissible set, test synthetic parameter recovery, require independent behavioural and historical checks and compare to simpler alternatives. Use a second heterogeneous-household approach for local comparative statics and a separate credit-accounting reference. Refit competing structures at equal effort. Keep the information set available to decision makers realistic.

**Gate** · Any failed required prediction weakens or removes the related claim. Archive negative results. Revisions after seeing historical scores require new evaluation data or an explicit retrospective label. Do not label an economic model externally validated because an independent program agrees with its arithmetic.

### H · Confirmatory experiment, if feasible

Development, independent evaluation and robustness exploration use disjoint worlds and immutable run definitions. Start with 32 development worlds. Forecast required runs from variance, rare-event precision and budget. The conservative finite-sample design can require tens of thousands of matched worlds, even when variability looks small. A narrow descriptive sensitivity result may be more informative than a prohibitively expensive test of an arbitrary margin. Change the question prospectively and label a new protocol if needed.

**Gate** · Prove the required support, bound the runtime and storage, lock a dated analysis with an independently reviewed implementation, then run it once. Confirm only for the actual frozen population, calibration, funding and law tested. Report estimates, uncertainty and distribution even if the headline fails. A successful payment contract is evidence about that contract. Establishing a distinct benefit of Bitcoin requires the interaction and a separate claim design.

### I · Choice, innovation and environmental consequences

Read [the real economy chapter](docs/REAL-ECONOMY.md). Begin with washing machines, housing and replacement finance. Test whether firms will profitably offer durable products when price, market power, verifiable quality, warranty liabilities, repair access and component bundling can change. Extend to a product with different failure economics before generalizing. Model venture projects and missing high-risk investment. Track consumption of resources, service quality, inventory, trade, rebound and infrastructure energy.

**Gate** · Balance every physical stock, normalize by actual delivered service and keep the absolute footprint. Report adverse cases, including longer use of inefficient equipment, restricted access due to upfront cost and warranties from failed firms. A broad sustainability claim fails if the environmental saving comes entirely from unmet needs or exported waste.

### J · International exposure, transition and strategic stress

Close two regions first, then build heterogeneous regions and national currencies. Validate trades, ownership and credit constraints. Distinguish adoption shocks and windfalls from outcomes in a mature standard. Cross an elastic and supply-constrained housing market with open and closed financial integration. Compare remittance recipients, creditors, debtors, exporters and households unable to access custody. Trace demographic turnover and inherited wealth. Eliminate any free external borrower of last resort.

**Gate** · Reconcile net foreign assets and every trade. Equalize budgets for guardrail searches and test them on unseen stress combinations. Preserve exits and failed households. Distinguish recovery, adaptation and an ex ante benefit from volatility. With thin international evidence, publish a synthetic multi-region mechanism result only.

### K · Release and communication

Start K01 as soon as prerequisites hold. Build a claim ledger, open-data retrieval scripts, pinned software, a short paper, limitations, raw-to-figure builder and a replication log. Give one independent reviewer the published materials alone. A failed replication blocks the affected public statistic. Invite critical review from both monetary and environmental economists without implying anyone has endorsed it. Record corrections, authorship, interests and provenance of code and writing. Use the [storyboard](docs/EXPLAINER.md) only after choosing the claims supported by the record. A film about why the answer changes with an assumption is a valid endpoint.

## When to walk away or simplify

| Discovery | Decision |
|---|---|
| A change in accounting order flips an effect | Diagnose the first divergent posting. If both conventions are defensible, report institutional dependence |
| Validation cannot distinguish two structures with opposite results | Report the reversal and the new observation that could distinguish them. Pause the broad ranking |
| A regime requires unpriced enforcement or permanent rescue | Price the cost with a payer or declare the case infeasible |
| Outcome depends on a freely chosen moral weight | Show the break-even weight and affected populations |
| The required sample does not fit the available machine | Keep development results exploratory. Reduce the scientific scope through a dated design change before new outcomes |
| Additional detail changes no policy ranking or forecast within tolerances | Retain the simpler implementation. Archive the comparison |

A final answer should identify which institutions do most of the work, who can undermine them, what the trade-offs cost, which welfare rankings survive rival assumptions and what evidence would change the conclusion. “Undetermined under present evidence” is an acceptable outcome.
