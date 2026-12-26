# Research protocol • draft 0.2

## 1. Which conclusion would survive a change of assumptions?

The long-run question is whether a Bitcoin monetary standard improves human welfare relative to feasible fiat institutions, for whom, over which horizon and at what risk. There is no historical randomized change to a global Bitcoin standard. Output here is evidence about **mechanisms conditional on constraints and behaviour**. Projections require further transport assumptions. The ambition is to locate breakpoints, identify feasible safeguards and narrow the range of credible claims. A result that neither regime dominates can be valuable.

A useful first paper can stand alone. *When can an earnings-contingent payment schedule insure borrowers without choking off new credit?* It requires an audited cohort, endogenous offers, a matched pool and a deposit bank, observed calibration and independent checks. It does not require a world simulator, Bitcoin adoption, or convincing a reviewer that the payment technology will prevail. A second paper can isolate monetary and geographical transmission. A third can measure service, materials and innovation under competing product and financing rules. Archive nulls and failures alongside persuasive examples.

Distinguish four evidence classes in captions and machine outputs. **Identity** follows algebraically. **Measured** describes a named dataset and vintage. **Conditional** reports a frozen simulator and a specified population. **Speculative** concerns behaviour, politics or adoption outside validation. Do not quietly promote a conditional estimate to an empirical treatment effect. A press-friendly story is the last output.

## 2. Units, treatments and causal contrasts

Use households, firms and intermediaries inside simulated economies. The independent stochastic observation for inference is the entire matched **world path**. Within-world observations share prices, institutions and shocks. For each exogenous draw, save every treatment's outcome, failure state and path ID. Freeze exogenous opportunities and innovations such as weather, productivity draws and preference shocks. Let prices, lending, defaults, sorting, learning and policy reactions diverge. Matching realized unemployment or output across regimes would block the effects under study.

Start with four internally coherent cells. F is a credible inflation-targeting fiat union. B is a mature Bitcoin union. C is conventional lending and X is **one** named alternative at a time. Keep market structure, enforcement, fiscal rules, starting real endowments and settlement service the same wherever feasible. Then vary funding and backstops separately. See [institutions](INSTITUTIONS.md). A global fiat union controls for currency union effects. A national fiat system with floating rates is a separate, policy-relevant comparison.

For any outcome Y at a declared horizon and draw s, estimate paired differences before averaging.

| Contrast | Formula | Question |
|---|---|---|
| Monetary effect under the reference contract | Y(B,C,s) − Y(F,C,s) | Who gains from the monetary change at these rules? |
| Contract effect under Bitcoin | Y(B,X,s) − Y(B,C,s) | Can this design help in a fixed-base system? |
| Contract effect under fiat | Y(F,X,s) − Y(F,C,s) | Is the benefit available independently of Bitcoin? |
| Interaction | [B,X − B,C] − [F,X − F,C] | Does the contract's effect change across standards? |
| Institutional package | Y(B,X,s) − Y(F,C,s) | What is the combined change? Never call this the pure monetary effect. |

Apply the same pairing to the probability of rationing, insolvency, loss of access and regime exit. Distinguish changes attributable to coverage, pricing, subsidy and risk allocation. Include issuance-matched conventional tokens, an appreciating fiat rule and identical-price-path diagnostics as controls. Keep the last diagnostic separate from total effects. Run a zero-label-effect test by relabelling identical policies. Identities and the unchanged policy must reproduce exactly under the reference implementation.

Two complementary comparisons are mandatory before a general claim. First vary one institutional rule at a time. Then allow **each side** the same design search budget and information, choose institutions on development scenarios and evaluate the two selected packages on untouched scenarios. Include comparable weak-policy cases on each side. An infeasible combination is a recorded structural absence with an explanation. Do not impute a favourable outcome.

## 3. Prospective hypotheses and defeat conditions

The earlier simulations are exploratory. They inform these questions and cannot count as confirmation. Lock the proposed endpoints, criteria and alternatives in a dated public release or external registry **before** evaluating new held-out results. A Git commit identifies a version. It is not third-party registration or peer review.

| Proposition | Competing explanation | Observation that defeats or narrows the claim |
|---|---|---|
| H1. The income cap with an extension reduces material shortfall at sustainable loan supply | Apparent insurance is a longer term, hidden subsidy or delayed write-off | Failure of the prespecified shortfall, access, investor value or liquidity bounds blocks a win. Loss of the effect at equal duration narrows attribution to the package |
| H2. An inelastic settlement base amplifies credit stress | Leverage, procyclical collateral rules or nondiversified liquidity account for the effect | Interaction vanishes with matched funding and comparable reserve insurance |
| H3. Purchasing-power gains reduce premature replacement | New units get cheap faster than labour or finance for a durable product becomes scarce | Fewer services or higher lifetime material use, or a repair rule explains the entire effect under both standards |
| H4. Better cash returns screen low-value investment | They suppress long-duration experiments, new entrants and competition | Falling entry, failed funding of positive social-return projects or higher quality-adjusted markups swamp resource savings |
| H5. Institutions can make the system improve after stress | Survivors look stronger because failed agents have disappeared | Repeat-shock gains vanish when including exits, foregone consumption, losses and foreclosed households |
| H6. A transition preserves the mature ranking | Initial coin distribution and nominal claims dominate | A sign reversal for a cohort, geography or plausible conversion rule limits the claim to a mature regime |

**Draft amendment, 26 December 2026.** The [decision rule](INFERENCE.md) now states which funding terms are feasible, removes ambiguity about subtracting custody twice and limits the primary claim to the combined contract. The control arms, eight statistical tests, margins and error allocation are unchanged. This proposal awaits economic review.

For H1, calculate the primary intention-to-treat outcome for all eligible households at the decision date including discouraged and rejected applicants. Fix their IDs before observing offers. Evaluate later entrants separately. Compare average discounted essential shortfall, funding probability and intermediary net present value per eligible applicant. Also report risk-adjusted value per loan, share of paths breaching liquidity constraints, residual balance, and credit still offered after a shock. One result per funded survivor confounds underwriting and treatment. A cash windfall from bankruptcy is a transfer, with lender and resource consequences. Value withdrawal, default and bankruptcy separately.

## 4. Measures of human outcomes

The penultimate output is a table of consequences. A currency cannot be declared good for humanity by a change in nominal prices, turnover or mean GDP. Use an invariant real basket or common pre-event price system. Report access and quality separately when rationing breaks the mapping from spending to consumption.

| Domain | Operational definition | Distribution or failure to retain |
|---|---|---|
| Essentials | Fixed-needs service quantities q* by location and family size. For weights w summing to 1, S = sum w × max(0,1 − delivered/q*) over positive needs. Person-weight and average over the declared quarters. | Housing, food, heat and transport components, headcount and depth, bottom starting quintile, new households and worst region |
| Cost of living | Hours of take-home work for the reference basket, plus availability and queues. Compare fixed baskets with cost of attaining fixed utility allowing substitution. | Nonworkers, renters, owners and rationed households stay visible. A zero wage has undefined hours, report count and transfer adequacy |
| Credit | Effective real internal cost including fees if a unique root exists, otherwise dated real flows and NPV. Share denied or discouraged, reasons and time to financing. | Loan vintage, income, first-time buyers, maturity tail, insolvency losses and public recapitalization incidence |
| Production and labour | Real final services and value added, employment, underemployment, involuntary idle capacity, paid and unpaid repair hours and leisure | Separate voluntary shorter hours from involuntary joblessness. Include unpaid household production in a satellite account |
| Choice and power | Number of affordable, available, substitutable offers at given quality, log-sum choice surplus where estimable, entry, exit, markups, ownership and switching cost | Avoid counting variants of a single restricted ecosystem as independent suppliers. List actual service gaps |
| Risk finance | Proposals funded, dilution, staged financing, founder control, discounted real returns net of losses and fees, survival and spillovers | Include rejected proposals, failures and long-tail winners. Track competition lost through acquisitions |
| Fairness | Consumption and net-wealth quantiles, top shares, mobility of starting cohorts, inheritance, rent and residual cash after essentials | Include zero and negative net worth. Flag Gini instability near zero mean. Show initial owners, debtors, nonowners and successive birth cohorts |
| Ecology | Virgin materials, operational and embodied energy, water, waste and CO2e per service, per person and whole system | Count imports, rebound, both payment systems and foregone service. Avoid double counting electricity or intermediate goods |
| Stability | Episodes of credit, settlement or employment failure, worst drawdown, cumulative service loss, duration, time to recovery and expected shortfall | Retain failures, gated withdrawals and regime exits. Right-censor paths still below threshold at horizon |

If preferences are estimated consistently, calculate consumption-equivalent variation by solving for the constant proportional adjustment of reference consumption that gives the alternative expected discounted utility. Use identical discount factors for comparison, preserve the reference path of hours, housing services and other nonconsumption inputs, and disclose the utility function. For log consumption, constant population, common time weights normalized to one and additive fixed nonconsumption terms, the fractional compensation is exp(U_alt − U_ref) − 1. Check this closed form. Handle zero consumption using a preregistered subsistence loss or an explicit corner state. Never erase hardship with a numerical floor. With heuristic agents this is an analyst's ethical valuation, distinct from revealed preference. [Jones and Klenow](https://doi.org/10.1257/aer.20110236) illustrate what broad welfare accounting entails. Do not invent mortality effects for a model without health outcomes.

## 5. Decision rule and normative choices

Before exposing the test scenarios, elicit or bracket practical tolerances in original units. Initial design values for discussion are in [the study file](../protocol/study.json). They are proposed research choices. Repeat the analysis at zero, half and twice each margin. Use equal person weights as the primary display, plus equal region weights, declining marginal utility and worst-quintile priority. Publish raw effects so a reader can reject the weights.

1. **Feasibility comes first.** All books must settle under the declared resolution law or record default, loss or exit. Positive lending with negative investor participation value requires an explicit subsidy, beneficiary, payer and capacity. A no-offer outcome is data. A numerical crash is an implementation failure.
2. **Separate the claims.** For a directional H1 win require the simultaneous adverse confidence bound for shortfall to exceed the specified improvement in the beneficial direction, credit access to meet its noninferiority margin, voluntary lender participation after costs, and the risk constraint to hold. Compare at the same funding mechanism. Report contract effects separately from any monetary attribution.
3. **Require broad coverage for a broad claim.** Check poor households, affected birth cohorts, systemic loss and physical budgets, as well as mean welfare. Compute Pareto dominance over the disclosed dimensions and practical margins. For the broader question, report dominance only when all protected outcomes meet the declared non-harm bounds and at least one improves materially across the supported structural variants. Missing dimensions make the conclusion partial. A robust loss is the reverse comparison. Otherwise label trade-offs, sensitivity or insufficient identification.
4. **Admit value conflicts.** Show the break-even ethical weights, probability of severe shocks or policy compliance required to flip a ranking. Compare minimax regret within each stated value system and model set. An unweighted fraction of scenarios is a design statistic, never a probability that a monetary system is better.

## 6. Robustness, adaptation and genuine antifragility

For each systemic disturbance, branch a paired 2×2 path from the same state. First shock present or absent, second common probe present or absent. Hold the recovery window and later shocks fixed. Run each branch with learning on and off. Estimate incremental real service loss from the second probe both after prior stress and after no stress. A smaller loss following stress is evidence of adaptation, conditional on survival accounting. Require the first shock's burden, retooling, liquidity reserves, deadweight losses and displaced investment in the comparison.

Use four distinct descriptions. **Robust** means small initial loss. **Resilient** means recovery. **Adaptive** means lower incremental harm on a later probe. Reserve **benefit from variability** for an ex ante welfare improvement under a mean-preserving spread of primitive shocks, including adverse tails, with stable access and the same resources. Test several amplitudes and horizons, symmetric and skewed disturbance families. Match the mean in levels, check any drift introduced by exponentiating log shocks, and repeat with fixed learning. A convex payoff to an option holder alone says nothing about social benefit.

Screen strategic reactions with best-response or regret tests on a small declared action grid before large runs. Evaluate reported income vs true income, borrower selection, lender rationing, shadow deposits, collateral rehypothecation, warranty evasion, related-party consolidation, capture of subsidies, strategic runs and costly exit. Allow contract entry, switching and institutional abandonment. Publish excess profits from deviations after detection and penalty costs. Profitable deviations imply a conditional rule simulation, not a demonstrated equilibrium.

## 7. Scientific reporting contract

Write a short research note before building the visual narrative. Provide the question, mechanism, competing account, data exclusions, specification registry and changes, calibration residuals, untouched tests, uncertainty, disagreement across structurally independent models, negative results, reproducibility instructions and a one-page limits statement. Report who bears the losses and which assumptions restore the competing result. Ask an economist and a computational modeller to review the design independently when available. Record invitations or review only if they occurred. No submission, endorsement or certification is implied.
