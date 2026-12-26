# E01 · Dated participation and pricing

From the repository root, run the synthetic examples and acceptance checks with Python 3.11 or later.

```sh
python3 -B -m lab.quotes
python3 -B tools/plan.py verify E01
```

| Synthetic case | Result |
|---|---|
| One-year advance of 100, 90% repayment, servicing cost of 1, constant basket price | The 129-price menu first offers 12.25%. Expected marginal lender value is +0.025 baskets. |
| Same case with a 12% ceiling | No offer. The best remaining price loses 0.2 baskets. |
| Separate eight-repayment ensemble at the selected 12.25% | Marginal value falls to −11.20 baskets. Training minus recheck is +11.225 baskets. The selected price stays at 12.25%. |
| Repaying types decline at 12.50%, while the defaulting type still accepts | At 12.50%, take-up falls from 100% to 10% and conditional marginal value falls to −101 baskets. |

The first case has 100 settlement ticks per nominal unit, a one-unit basket, a 100-unit advance and a 101-unit subscription. A paid loan settles 112.25 at quarter 4. The provider collects one unit whether the borrower repays or defaults. Custody returns the full subscription on the common valuation date. Holding the extra unit in both paths funds the unconditional cost. Expected surplus at 12.25% is `0.9 × 112.25 − 101 = 0.025`. The exact break-even coupon before rounding is `101/90 − 1`.

## Inputs at the quote

- An immutable `Application` holds the need ID, observed purpose and geography, requested principal, verified reference income, leverage, payment burden, income volatility, verification stamp and quote stamp. The applicant's verification stamp must be at or before the quote. The caller verifies and assembles the ratios from published or consented information. In the fixture, leverage is debt divided by asset value, burden is scheduled debt service divided by verified income, and volatility is the standard deviation of verified earnings divided by their positive mean. The cut points are imposed, dated inputs to `Segmenter`. A value exactly at a cut enters the higher bucket.
- `Ensemble` supplies a predeclared segment, family, availability stamp and positive exact weights. The lender sees a synthetic distribution of potential applicants in that segment. A `BorrowerPath` gives each hypothetical type its private reservation coupon. Borrowers choose the loan when the coupon is below that limit. The resulting take-up and mix vary at every price. Realized hypothetical earnings and cleared cash then determine service. The live application supplies only verified fields to the lender.
- Rates are signed integer basis points of the effective annual coupon. The default search covers −200 through 3,000 in 25-basis-point steps. `price_menu` takes the full declared sorted menu, reports boundary hits and picks its first qualifying row. `Product` supports the one-year bullet fixture and the D01 level, cap and share schedules. D01 designs use quarterly accrual. Amounts use exact ticks and D01 rounding. The bullet rounds total due to the nearest tick, ties to even.

## Cash and valuation

Each accepted training draw has a `with_loan` and a `without_loan` portfolio path. Both start with the same subscription, fixed overhead, opportunities and basket prices. Initial draws pay the seller and use the pool's available cash. A binding fee is reserved before each draw, paid at that loan's expiry or at the common horizon if earlier, and survives borrower default. Available borrower cash on the tape is prefunded in a named household account. D01 computes each payment from its current loan balance, verified earnings and that quarter's available cash above protection. Cash posts through D03's balanced transfer primitive. Each branch records its journal, dated decisions, and opening and closing accounts. D01 servicing records attach to the collection journal.

`Funding` chooses a horizon, a quarterly discount, fixed and per-loan costs, and whether to distribute current receipts after continuation allocations and payment reservations. The default retains receipts until liquidation. Residual pool cash pays out once at the horizon. Unsold debt is listed at face with zero proceeds. The priced D01 scenarios use expiry and simulated cleared payments. D05's actual workout recoveries, costs and distributions flow through the same `investor_baskets` reducer. The acceptance check reconciles it to D05's unit-weight and 1%-discounted results over 60 quarters.

For each dated investor flow, the reducer divides signed settlement ticks by that quarter's positive basket price. Discounted values also divide by `(1 + quarterly_discount) ** quarter_offset`. The row reports the accepted-pool expected difference against the no-incremental-loan path, with and without discounting. Discounted marginal value must meet the nonnegative lender hurdle. One representative investor must strictly prefer the funded portfolio to D03 custody with the same contribution and an optional fee, plus a nonnegative basket premium for a better accessible or more liquid alternative. `capacity_feasible_take_up` measures hypothetical borrower demand that fits the cash reservation. A viable row and its dated offer require the investor check. A no-offer result gives a reason, and each price keeps its own decision and scenario trace where valued.

## Continuation and independent recheck

`fit_continuation` fits one representative standalone training tape per segment before the current quote. It freezes the lowest viable price or an absent entry in a table. During scenario replay, a future application follows the servicing phase in its quarter. The same policy and new opportunity tape govern both portfolio paths. A lookup uses the future applicant's verified observables, then private take-up and residual cash determine whether the loan funds. Draws occur after their quote stamp. A missing entry gives `no_continuation_offer`. Date and need-ID order breaks simultaneous allocation ties in this single-pool reference. Runtime is bounded by the declared menu, finite tapes and valuation horizon.

`recheck_quote` values the chosen coupon using the frozen terms and policy at a separate scenario family. Fit draw IDs, including continuation training IDs, cannot appear in recheck. It reports both marginal and participant training-minus-recheck gaps. A validation pool with zero take-up has unavailable value and gap fields. Validation can fail at the posted price without changing the training decision.

```python
from lab.quotes import diagnostic_grid, one_year_example, price_menu, recheck_quote

application, segmenter, product, funding, training, validation = one_year_example()
menu = price_menu(application, segmenter, product, funding, training, diagnostic_grid())
assert menu.offer.coupon_bps == 1225
assert recheck_quote(menu, validation).row.coupon_bps == menu.offer.coupon_bps
```

A market caller can supply a lender-specific observable segment, a declared pricing grid and a reweighted mixture of applicants, and inspect the full menu before clearing. The `Offer` gives the need, product, unit, principal, coupon, reference income, quote stamp, training family and inclusive expiry quarter. An absent offer retains a reason.

Scenario weights specify assumptions and cannot supply cash. A disjoint scenario ID records provenance. Its statistical independence depends on the caller's scenario generation. The fixtures impose private willingness limits, repayment paths and cash. The pricing replay models a representative prefunded pool. Competing lenders, tranche-specific utility, liquidity facilities, longer-run recovery scenarios, and bank balance-sheet and capital effects require separate work.
