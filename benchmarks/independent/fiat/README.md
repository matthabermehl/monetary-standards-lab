# Coupled fiat economy for the local HANK comparison

This quarterly synthetic economy pays wages, produces and sells one perishable good, distributes realized profit and services a tax-financed indexed public note. The sticky and flexible cases run through the same issued-fiat F03 settlement ledger, E03 postings and F02 issuer rule. The model is a small alternative to the [F04 country reference](../../../lab/country/README.md), which has a different production and household economy. It supplies a controlled local comparison for [the one-asset HANK replay](../README.md).

## Reproduce

From the repository root with Python 3.11 or newer, using only the standard library.

```sh
python3 -B -m benchmarks.independent.fiat
python3 -B -m unittest discover -s benchmarks/independent/fiat -v
```

For a historical simulation or sensitivity analysis, supply successive productivity **level deviations** about 1. The first supplied value is quarter 1. Values from future quarters never enter current decisions. Rates are quarterly decimals. Consumption and output are reference-good quantities. Price is a nominal quote for one unit of the good. The clock has no mapping to specific calendar dates. The caller owns the conversion of dated input vintages and the choice of comparable observation definitions.

```python
from dataclasses import replace

from benchmarks.independent.fiat import FiatConfig, productivity_path, simulate

config = replace(FiatConfig(), income_response=0.5, price_adjustment=0.3)
run = simulate(productivity_path(160, impact=0.001, persistence=0.8), config)
print(run.survived, float(run.quarters[0].consumption), run.quarters[0].residuals)
```

Use `price_mode='flexible'` for immediate repricing. `wage_response`, `income_response`, `liquidity_response` and `rate_response` alter the behaviours below. The first two have bounds from 0 to 1 and 0 to 0.85, respectively. Sticky price adjustment is in (0, 1], the liquidity response is in [0, 1] and the rate response is nonnegative. `household_cash` and `firm_cash` change initial liquidity in nominal units, and `cash_shift` transfers opening cash from the high to the low type while keeping the total unchanged. `run.steady` records the analytical reference normalizations. The reference can be infeasible from altered opening stocks. Each quarter reports realized measures, household orders and allocations, note marks, paid flows, scrappage and exact accounting residuals. `run.journal` gives the dated E03 entries for all observed quarters.

## Quarterly rules

- **Population and opening stocks.** One low and one high type each supply hours with efficiencies 0.8 and 1.2. Both work 0.5 hours in steady state, giving one effective labour unit and wage-income shares of 0.4 and 0.6. The types jointly hold real public notes of 5.6, split by these shares, and non-interest-bearing cash of 0.3. The firm opens with cash of 1. The Treasury opens with zero cash. The central bank has paired base-money liabilities against the cash. The zero-balance bank provides the issuer's required funding account. The benchmark has no private borrowing, origination, recapitalization, reserve interest payouts or base changes after opening.
- **Available information and pricing.** At quarter open, the F02 rule uses the published preceding quarter's inflation. The target is zero, the intercept is 0.005 quarterly, the inflation coefficient is 1.5, smoothing and the output-gap coefficient are zero, and the nominal rate has a zero floor. Supply the policy book with simple annualized inputs at four times their quarterly rates. The firm quotes a nominal wage per effective hour of `(5/6) × [1 + wage_response × (Z − 1)]`. Its target price is that wage times `1.2 / Z`. Flexible quotes reach the target each quarter. Sticky quotes move 25% of the gap by default.
- **Orders, labour and production.** Each household starts from its steady quantity share. Orders respond to expected wages at last quarter's work intensity and the current real wage, last quarter's paid real dividends, real opening cash relative to its target, and the nominal policy decision deflated using last quarter's inflation. The two propensities to spend from income are the common coefficient plus and minus 0.15, with a minimum of zero. The default common income, liquidity and rate coefficients are 0.45, 0.15 and 2. The firm meets demand as far as prefunded payroll and 1.5 effective labour units permit. Hiring splits hours evenly across types. All workers receive the booked wage. Production equals hired effective labour times current productivity. Monetary rounding uses nearest ticks with ties to even.
- **Treasury.** A bilateral note register holds constant real faces. It marks each asset and matching obligation at the current price. The note register keeps the real-indexed claims under separate ownership from the cash ledger, as F02's maturity-based fixed-rate nominal bond operations cannot service these terms. The realized real rate is `r = (1+i)/(1+inflation) − 1`. The signed coupon and contemporaneous tax each accrue at `r × 5.6` real units. This allocation is proportional to note holdings, which keeps the steady earnings shares. Positive taxes fund interest. Negative coupons fund matching tax rebates. In a shortfall, the Treasury pays the funded amount pro rata to the two claimants. The quarter reports both unpaid sides and ends the run. There is no forced refinancing. At every quote, `change in marked nominal debt + unrounded cash coupon` equals `i × prior marked nominal debt`. The price grid is 25 currency ticks per good, preserving integer nominal marks for both faces. Fractional coupon ticks carry to the next assessment and remain visible at the end.
- **Trade and close.** The firm offers the actual production pro rata to outstanding requests. Purchases settle only up to cash available after wages and fiscal flows. Unsold output spoils that quarter. The reported physical production includes scrappage, which the goods balance reports separately from consumption. All actual sales go to households. Profits from actual sales after wages flow to both households according to their earnings shares. Losses reduce the firm's funded cash. Cash, the treasury budget, nominal revaluation, real household wealth, total issued liabilities, production and labour all reconcile. A quarter with zero production reports `no_production` and ends the run. A price that rounds to zero raises a quote error.

## Baseline and local results

At the stated opening stocks, the two price rules sustain exact steady output and consumption of 1, productivity and price of 1, markup of 1.2, effective real wage of 5/6 before rounding, nominal and real quarterly rates of 0.005, real public debt of 5.6 and tax and interest of 0.028. The 100- and 200-quarter zero paths have unchanged cash balances, output and consumption in both modes. A redistribution of 0.04 in opening household cash converges within three currency ticks of the default distribution in 200 quarters in both modes. The experiments show stationarity conditional on the specified stocks. A different permanent stock of cash can support a different allocation.

Both price modes see the same unanticipated current-quarter increase of 0.1% in productivity followed by a path decaying at 0.8 per quarter. The simulated households and policy rule use lagged information as described above.

| Coupled case | Consumption impact (%) | Output impact (%) | Consumption, four quarters (%-quarters) | Output, four quarters (%-quarters) |
|---|---:|---:|---:|---:|
| Sticky prices | +0.019922066 | +0.019922066 | +0.074334053 | +0.074334053 |
| Flexible prices | +0.037698920 | +0.037698920 | +0.115108047 | +0.115108047 |

The first 80 quarters match exactly when repeated with a horizon of 160. All accounting residuals are zero. Actual quotes differ from the corresponding unrounded pricing rule by at most half a quote tick. At quarter 160, output differs from one by at most 4e-12. The sticky quote can remain a few lattice ticks from one when the adjustment is too small to change the quote. Both models sustain production and paid debt service over the full small innovation. Neither small-shock path scraps any goods.

The flexible path's fourth-quarter response is −0.006785% for both quantities. The [HANK flexible real path](../results.json) stays positive. As the coupled price recovers from its initial fall, prior inflation raises the expected real rate used in current orders. Holding the quarter's inherited state fixed, the rate term reduces orders by 0.009494% of steady output, exceeding the positive contributions from expected wages (0.000359%), dividends (0.000967%) and liquidity (0.001382%). This decomposition describes the specified local rules. Replaying the whole path with a zero rate response changes earlier employment and dividends as well.

The flexible model with a 25% productivity drop raises the first price to 1.2. The signed quarterly real rate is −0.1625 and cash coupon and tax are each −1.092 nominal units. Currency flows are repayments from households and tax rebates from the Treasury. The increase in the nominal debt mark of 1.12 plus the signed coupon of −1.092 equals 0.028 in accrued nominal return. A planned five-quarter repetition of the 25% drop ends in quarter two under flexible prices, with 0.962 of unpaid tax and interest on each side. Starting without firm or household cash produces an immediate failure and keeps the 0.028 of unpaid tax and interest visible. Redirecting an otherwise balanced goods transfer to an unrelated Treasury account triggers the accounting check.

## Comparison boundaries

The benchmark matches the HANK steady debt ratio, returns, markup, borrowing floor and fiscal rule, together with the slope and timing of the lagged nominal rule near its intercept. HANK has a single real saving asset and households solve an intertemporal consumption and labour problem under persistent individual earnings transitions. Here, the public note supply stays in fixed hands and an additional 1.3 of transactional cash supports binding settlement. Net fiscal receipts and coupons cancel for each holder absent arrears and sub-tick distribution effects. Employment follows funded demand, the two fixed types have no idiosyncratic transitions, and consumption follows a backward-looking rule. The flexible quote clears the firm's markup condition around an anchored nominal wage. That extra wage-setting equation closes a forward path for real activity and prices, while the flexible HANK replay solves for the real allocation with a separate diagnostic of its original nominal rule. The ordering of these local responses can be checked without assuming equal magnitudes or treating the coupled benchmark as empirical calibration. The synthetic funding stresses demonstrate the model's own accounting boundary.
