# Implementation contracts for the reference engine

These are interfaces for future delivery. The [first research checks](../README.md#first-research-checks) exercise the study definitions, evidence catalog and separate macroeconomic benchmark. Later acceptance tests remain defined by the work register.

## One owner per interface

Start with Python 3.11 or later and standard-library tests, typed immutable inputs and explicit state transitions. Introduce array libraries when profiling justifies them, apart from the pinned random generator. Keep the Julia replication in a separate locked process. Exchange immutable tables at the boundary. No shared mutable object between monetary arms. Adopt the smallest storage contract that supports inspection and keyed replay. A CSV fixture plus JSON metadata suffices before large Parquet runs.

Use [the institutional phase order](INSTITUTIONS.md). Each phase reads an immutable snapshot and a dated information set, proposes events, and sends them to one deterministic clearing operation. Only validated postings change accounting state. All market decisions, even unfilled needs and closed accounts, carry a reason code. Never use the current order of rows as economic priority.

| Future boundary | Required inputs | Required outputs |
|---|---|---|
| initialize | population, stock and ownership tables, initial currency and claims, configuration | states, balanced opening journal, immutable potential actor IDs, information vintages |
| plan | actor view, opportunities, forecasts, addressed draws | requested service, action set, limit prices, funds to reserve, declined alternatives |
| quote | application, permissible credit history, lender portfolios, training policy | dated executable terms or refusal, expiry, amount, price decomposition, participation values |
| clear | signed intents, inventory, collateral, priority rule, available settlement | matched orders, residuals, frozen and released reservations, paired postings |
| service | claims, dates, posted cash, indices, tax and priority rules | interest, instalments, arrears, losses, ownership, workout events, paid services |
| close | ledgers, quantities, labour, releases due, snapshots | identity residuals, indicators, published information, next state and checkpoint |
| reduce | all world arms, cohort map, price indices, denominators | per-world estimands, reason-coded missingness, convergence and failure register |

The orchestrator owns public types and version changes. The builder of a feature owns only the area and test path listed in the register. If a field is missing, supply the smallest failing integration case before changing shared interfaces. Maintain a small run of two households, two banks, one productive firm, one asset and two regions. Make each new module support this case, a zero-size case and a consciously adversarial case.

## Minimum records

Use stable column names in snake case. Store period, branch, world and study on every row or partition. All financial amounts include currency and tick definition. For model comparisons carry reference basket units and index date. Monetary balances are exact. Use explicit fractions or high precision for accrual with a carried residual, a declared tie rule and a final rounding entry. Never use ad hoc tolerance for a missing tick.

| Table | Keys and required fields |
|---|---|
| actors | actor_id, type, birth, exit, region, cohort, initial_group, household_id, representation_weight |
| accounts | account_id, holder, issuer_or_outside, instrument, currency, seniority, availability, restricted_ticks |
| postings | event_id, leg_id, phase, sequence, account_id, counterparty, debit_ticks, credit_ticks, claim_id, reason |
| claims | claim_id, obligor, owner, vintage, currency, original_terms_id, reset_rule, balance, arrears_memo, allowance, due, workout_state, lien_id |
| needs | need_id, eligible_at, actor_id, reference_quantity, observed_quantity, local_index, outside_option, unavailable_reason |
| offers | need_id, offer_id, lender, information_date, terms_id, decision, price, probability_source, rejection_reason, reservation_id, settlement_event |
| assets and service | asset_id, legal_owner, user_id, location, vintage, capacity, component_state, warranty, service_qty, downtime, title_event |
| shipments | shipment_id, seller, buyer, good_id, constraint, quantity, price_basis, dispatch, arrival, clearing_event |
| observations | source_id, unit, population, vintage, available_at, observed_period, value_or_status, transform_id, permitted_role |
| outcomes | metric_id, population_id, date, unit, numerator, denominator, value_or_status, source_event_set, failure_state |

Sampling weights cannot manufacture settlement funds. Start the interacting simulation with explicit unit-weight actors drawn from the joint population. Use survey weights for fitting and sample selection. If agent groups later represent multiple people, conserve balances and quantities at group scale, split groups on heterogeneous outcomes and prove agreement on a replicated microcase. Record the effective concentration of represented counterparties.

**Double-entry example.** When a bank issues 10, debit loans 10 and credit deposits 10 on its books. Debit the customer's deposit asset and credit debt on the customer's books. A different bank receiving the customer's payment debits reserves and credits the seller's deposit, while the originating bank debits deposits and credits reserves. Post customer and seller entries including title or goods. No wage income occurs at origination. Keep inside instruments paired globally. A Bitcoin payment transfers an outside asset without creating a counterpart liability.

## Run and evidence chain

1. Before a run validate the schema, data roles, parameter bounds, dimensional consistency, seed registry, intervention feasibility and device capacity. Keep an assumption ledger with ID, equation, units, evidence or reason imposed, lower and upper support, dependencies, calibration role, affected claims and falsifier. Never silently fill missing inputs with an earlier pilot value.
2. Save a unique run folder with configuration, repository revision, dependency locks, data fingerprints, compiler and numeric modes, origin clock, commit status, environment summary, rights and planned IDs. Use a separate directory per process. No working directory deletion or shared mutable data cache. Use [compute safeguards](COMPUTE.md) for resume and independent checks.
3. In each phase assert debit/credit balance by entity and currency, matching financial claims, exclusive ownership, valid chronology and closed reservations. At close check physical conservation, changes in net worth including revaluation and transfers, and national accounts in comparable prices. Separate a borrower's repayment from newly produced value. Check world sums separately from country flows. Validate every quarter individually.
4. On failure preserve the earliest relevant event, pre-state, offending invariant, affected path and minimal replay command. Use fixed states such as valid, economic_default, economic_exit, unresolved_market, invalid_numeric and incomplete_io. Economic outcomes keep their weight. A technical failure cannot be relabelled as a default.
5. Store diagnostics on all draws and full traces on preregistered audit draws, overflows and failures. A manifest joins claim → table cell → reducer → world IDs → configuration → input source and revision. Have a second program build one result from raw postings and test that deliberate removal of a difficult world blocks inference.

## Experiment ladder

First run exact cases and zero-policy placebos. Then use illustrative four-arm development runs with 100, 1,000 and 10,000 households and identical quarterly decision windows. Test dense and sparse markets before moving up. Compare fixed agent counts with refined representation and alternative wealth tails. These scales are engineering proposals. Use [registered precision](INFERENCE.md), convergence and actual throughput to set research scale.

Start with one structural rule change at a time. Screen combined changes with paired parameter designs on the development set. Avoid the full Cartesian product. Cross the key suspected interactions deliberately, including debt maturity × wage rigidity, price surprises × leverage, bank structure × liquidity policy, repair access × warranty, buyer cash × product durability, market concentration × credit, and mining cost × resource savings. Use independent unused scenario families for policy selection checks. Store negative, infeasible and untested cells distinctly.

Proposed initial stress probes are a 10% employment income loss for two quarters, a 20% fall in housing collateral values, a 30% deposit withdrawal request and one missed imported input shipment. Apply them separately, then in sequences and jointly. Compare surprises to anticipated changes and local to shared disturbances. Replace arbitrary magnitudes with measured ranges before quantitative interpretation. Do not force an endogenous price fall and also impose the same collateral loss a second time.

## Release packet

Each versioned claim needs an estimand, population, unit, measured or conditional status, intervention, comparator, horizon, uncertainty, what would reverse it, disqualifying failures and evidence pointers. Record public or restricted status for every input. Provide exact retrieval and execution commands, environment locks, expected time and disk footprint, checksum list, data appendix, scripts for all tables and figures, change log and an independent replay receipt. Include a model description following [ODD](https://pubs.usgs.gov/publication/70209554) and a reproducibility audit using [AEA guidance](https://aeadataeditor.github.io/aea-de-guidance/reproducibility-checks). Design the public test path so it can run offline on synthetic data. Keep full replications separate from fast code checks and explicitly report skipped components.
