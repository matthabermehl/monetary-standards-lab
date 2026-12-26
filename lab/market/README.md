# E02 · Credit market clearing

Run the synthetic acceptance cases from the repository root in the environment used by B02.

```sh
python3 -B tools/plan.py verify E02
```

| Synthetic change | Result |
|---|---|
| A 100-unit, one-year advance, 90% repayment, one-unit servicing fee | A fixed 12% coupon produces no offer. Repricing first clears at 12.25%, worth 0.025 marginal baskets. Matching the value of a fixed 15% benchmark requires 15% on this grid. |
| Repayment probability falls to 80% | The investor declines at 26.25% because custody ties the expected loan return. 26.50% clears. If repayers instead leave above 12.50%, a 15% post fails even in the original 90% pool. |
| Four ticks of overhead and two 10,100-tick credit slots | The two loans clear at 12.25% and leave 0.01 baskets beyond custody. With just one slot the same terms lose 0.015 baskets, and 15% clears one loan. |
| Capped payments, optional income reporting, 50% audit | Concealing 25% saves 53 ticks before auditing. Expected correction costs 26.5 ticks and the collectible penalty costs 6.25. Net private gain is 20.25 ticks. Full auditing restores truthful reporting in the fixture. |
| Two regions, two lenders and a finite price menu | One case repeats on a four-sweep cycle. A change in cash and outside preferences gives different fixed points from low and high starting quotes. |

## Decision inputs

A `Market` clears one vintage, settlement unit and contract design. Each `Need` supplies an immutable E01 application, permanent borrower ID, permanent need slot and a private borrower forecast. Multiple needs for an actor require jointly feasible forecasts supplied by the caller. The stamped application carries the available underwriting information. Each lender identifies its funding account, its actual available cash as of that vintage, its standing exposure and its dated synthetic training tapes. A tape for a cell admits that verified segment to underwriting. An empty tape supplies no evidence for pricing in its cell. Lenders use their own training tapes and the E01 segment and terms. A live applicant's private earnings, cash forecast, willingness and reporting preference inform borrower choice only.

The reporting grid starts at zero, can also include 10% and 25%, and pertains to eligible servicing income under the cap or share schedule. For each price, compare the no-loan option with borrower surplus equal to principal × (reservation coupon − offered coupon) / 10,000, plus repayment savings from the best reporting action. This tick-equivalent preference is an assumption. Concealment incurs the declared cost per hidden tick. An audit corrects eligible income over the simulated loan and charges the declared penalty up to aggregate residual cash forecast after truthful loan payments. Reporting changes the income eligible for those payments, keeping available cash held fixed. E01 values the training tape under the chosen reporting behavior and exact audit weights. The model puts no penalty revenue in the lender's receipts. Forecasts represent ex ante inputs. Actual audits, collections and any resource or tax consequences belong in subsequent accounting.

## Cash, lottery and solver

Per accepted loan, E01's paired cash journals give expected discounted marginal baskets. A funded book sums these values and compares them against fixed overhead, the fee-adjusted custody alternative and the investor's premium for accessible liquidity. The fixed fee is reserved once when loans are allocated for that pool. Its valuation uses the common terminal basket price and discount for that lender. Per-loan fees are reserved with each advance. Retention and interim distribution follow the lender's E01 funding policy. This additive calculation uses a common dated basket path within each lender and independent origination valuations, with no recycling of collections into new loans during this vintage or fixed costs outside the funded pool.

A lender-specific rank comes from B02's `credit_lottery` address with the applicant actor, lender peer, quarter and need slot. The borrower prefers no loan at zero surplus and uses coupon then lender ID to resolve positive ties. Each lender tentatively fills indivisible applications in rank order and allows rejected applicants to try another lender. A rank recheck gives higher-ranked applicants access to capacity freed during those rounds, including capacity freed when a larger loan drops from a book. There is no maximum-volume objective. Budgets constrain principal plus fees, and a regional cap constrains prior plus new principal. An explicit commitment also limits total prior plus new principal. An investor whose allocated portfolio fails strict participation withdraws for the auction, and applicants are matched again with the remaining investors. Together these rules can produce zero loans.

The price-search action is one coupon or withdrawal per admitted cell, with up to 4,096 profiles per lender. Each unilateral search holds rival posts fixed and chooses the first feasible profile in ascending-coupon order, with withdrawal last. Cell search order follows the earliest permanent actor and slot in the cell. Feasibility requires each posted cell to fund a loan and the allocated book to meet the cash, exposure, lender hurdle and investor tests. Stable lender IDs determine the rotating sweep order. Convergence requires no intra-sweep quote updates and a repeated allocation. A cycle includes the next rotation position in its identity. Check both starts. The 100-sweep ceiling and cycle diagnostics preserve failed runs separately. A rank recheck also reports a repeated allocation state or its own limit if either prevents clearing. These cases produce no executable intents. Invalid inputs and arithmetic errors stop the operation rather than assigning an economic reason. The result describes the declared posted-price rule. The training mix is conditional on verified cell, product, simulated coupon acceptance and reporting, with no inference of private risk from rival choice inside a cell.

## Coupling to the ledger

```python
from lab.market import Lender, Market, Need, Post
from lab.quotes import one_year_example

application, segmenter, product, funding, training, _ = one_year_example()
need = Need(101, 0, application, training.scenarios[0].borrower)
lender = Lender(1, "lender.cash", funding, (training,), (1200, 1225, 1500))
market = Market(application.quoted_at, segmenter, product, (need,), (lender,))
fixed = market.clear((Post(1, training.segment, 1500),))
repriced = market.solve(start="low")
equal_value = market.solve(start="high", hurdle_baskets_per_tick=fixed.marginal_baskets_per_tick)
assert repriced.intents[0].offer.coupon_bps == 1225
assert equal_value.intents[0].offer.coupon_bps == 1500
```

The fixed and endogenous comparators report expected marginal baskets per advanced tick. The equal-value comparator requires at least the declared reference value per tick. A finite grid can overshoot. Both comparators apply the same strict investor participation check.

Use `Clearing.intents` for a valid fixed auction and `Solution.intents` for endogenous pricing. They carry the E01 offer, borrower, lender, named funding account and per-loan reserve. `Portfolio` gives the corresponding fixed and total reserve in ticks. `Solution.sweeps` records tentative posts, allocations and reserves. On an unresolved run, `Solution.clearing` reports unresolved needs and zero new reserves or exposure, while retaining the opening funding commitments. The integration caller must validate the live balances and claims and commit reserves, payment, debt and any title or lien through the applicable ledger. Only that settlement enters the credit-access numerator. Each application is retained in the decision trace with reasons for rejected or rationed alternatives. Example cash balances and scenarios are synthetic. Market output cannot establish a calibrated participation rate, settled loan count or equilibrium outside the stated rules.
