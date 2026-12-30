# Federal and provincial issuer ledgers

`issuers.State` carries independent `public.bonds.State` federal and provincial
treasuries. Each preserves its own nominal cash, outstanding fixed-coupon claims,
maturity dates and fractional coupon remainders. All payment and face quantities
are integer nominal ticks. Annual rates are exact rational values at settlement.
The aggregate state exposes `principal`, `bonds`, `cash`, `central_principal`,
`central_equity`, `quarter` and `reserve_counterpart`. The latter is the reserve
liability contribution of these central-bank bond assets less retained coupon
equity, not the entire monetary system's reserve stock.

## Integrated opening allocation

The study uses the [1997Q1 balance sheet and accounts](sources.md) at quarter end. Each book stock divided by quarterly nominal GDP scales the opening simulation's measured nominal output, including shelter and public value added. Use book liabilities as a face proxy. The federal and provincial annual coupon proxies are four times quarterly debt interest divided by total book liabilities, 6.69% and 6.26%. Applying these rates to bonds alone reproduces only 51% and 63% of the respective recorded interest bills. Bills and other liabilities remain outside the ledger.

The [1998 Department of Finance report, table V](https://www.canada.ca/content/dam/fin/migration/dtman/pdf/dtman98e.pdf#page=44) records $91.3 billion of marketable federal bonds held abroad on March 31, 1997. Relative to the wider $333.676 billion book category this gives a rough foreign allocation of 27.36%. Assume 5% central and the rest domestic. Assume 20% provincial foreign and the rest domestic. These integrated shares supersede the standalone synthetic defaults below. Attribute central assets to existing opening reserves without adding cash. Gross issuance includes exchanges of old securities and is distinct from net borrowing.

## Opening stock and funded renewal

`opening(federal_face=..., provincial_face=..., federal_coupon=...,
provincial_coupon=..., federal_domestic_bps=6000,
federal_central_bps=1000, provincial_domestic_bps=7000, quarters=20)` divides
each jurisdiction's inherited face by named holder. Foreign holders own the
residual share. Each holder's stock is distributed evenly across maturities one
through `quarters`, with residual ticks placed at earlier maturities. The opening
face and holder totals are conserved exactly. There are no provincial central
claims. Central federal holdings have an equal opening reserve counterpart and
zero opening retained equity. These shares and the uniform maturity distribution
are exposed synthetic assumptions; historical faces and coupon inputs do not
establish the maturity or holder distributions.

At maturity, private owners may exchange the selected fraction `rollover_bps` of
their principal for new securities if the offered yield meets their observable
hurdle. Domestic and foreign renewals are independent by jurisdiction and owner
class. The default renews all eligible face. Renewal is funded by the surrendered
claim's simultaneous redemption: its principal is added to that holder's auction
capacity and settlement cash ceiling. Thus only purchases exceeding redeemed
principal require unlocked deposits. Coupons are excluded from bid capacity and
cannot fund same-auction purchases. Partial renewal and refusal remain possible.

The hurdle is the greater of the policy rate and expected inflation plus 0.005.
`coupons(rate, inflation, provincial_spread=.005)` returns a federal offered
coupon equal to the greater of policy plus 0.005 and expected inflation plus
0.01, and a provincial coupon higher by the supplied spread. These are explicit
behavioral assumptions, not an estimated yield curve or an empirical finding
about investor participation. At these default offers owners meet the hurdle;
`rollover_bps` records the participation choice separately from liquid saving.

New domestic deposits are divided between jurisdictions in proportion to their
additional private funding needs, then `public.bonds.market_bid` applies the
local offered yield, inflation outlook and policy alternative to each reserved
pool. The common foreign cash offer is divided across the same needs exactly
once. This reservation rule is predetermined; unused reservations do not become
a residual buyer or transfer between treasuries within the auction. As a result,
a shortage can coexist with unused cash held by an unwilling bidder.

## Quarterly API and ordering

```python
settle(state, *, federal_revenue, provincial_revenue,
       federal_requested, provincial_requested, domestic_cash, foreign_bid,
       rate, inflation, year, quarter,
       federal_mandatory=0, provincial_mandatory=0, grant=0,
       primary=True, foreign_bids=True, rollover_bps=10000,
       provincial_spread=.005, primary_limit=None, maturity=20)
```

Revenue inputs have already been collected; requests include their respective
mandatory portions and exclude `grant`. The federal request and mandatory payment
are each increased by `grant`; provincial receipts are increased by the same
amount. Federal settlement occurs before provincial settlement. Inputs are
immutable, so failure commits neither treasury. A federal grant cannot be paid
from hypothetical provincial receipts. Consolidated `spending` and `revenue`
exclude this internal transfer; subledger fields include their actual cash legs.

`foreign_bid` is one common maximum offer of new unlocked foreign cash before
division. It excludes private maturity exchanges. `foreign_bids=False` disables
both new foreign bids and foreign renewals. `primary=False` disables routine
central purchases. Federal primary purchases, including replacement of maturing
central claims, remain bounded by the dated federal auction-share cap from
`public.bonds.primary_bps_for`; `primary_limit` supplies an optional further
absolute ceiling. Central holdings do not renew outside that auction. No new
central provincial purchases are permitted. Receipts and funded auctions pay
interest and principal before mandatory payments and discretionary spending.
Insufficient service or mandatory funds raise `FundingError`; discretionary
shortfalls remain `unfunded` rather than being filled by an external backstop.

The result inherits all `public.bonds.Settlement` fields and derived properties,
with `.federal`, `.provincial` and `.grant` added. Its state is the pair state.
`domestic_delta` and `foreign_delta` are net holder cash changes after principal,
coupons and purchases. Coupon remittances use prior-quarter retained central
equity. The exact aggregate identities are:

- Change in treasury cash + consolidated spending - consolidated revenue +
  domestic holder cash change + foreign holder cash change = reserve change.
- Change in central bond assets = reserve change + change in central equity.

The caller remains responsible for reconciling household-level allocation and
rounding refunds after the fiscal close. This module never invents those funds.

## Reproduction and retained failures

Run `python3 -B -m unittest studies.fit.fiscal.test_issuers
studies.fit.public.test_bonds -v` from the repository root. Twenty tests passed
in the development environment. The synthetic 1,500-face maturity exchange
succeeds with zero liquid deposits, while the same claim with disabled renewal
fails. A half-renewed 100-face provincial claim needs 51 cash ticks for its other
50 principal and one coupon: 50 fails and 51 succeeds. Other retained negatives
cover an unfunded mandatory grant, unavailable coupon funds, foreign refusal,
unconditional central rollover and attempted provincial central holdings.
Tests also verify exact holder opening stocks, shared foreign cash, lagged
remittance, distinct treasury carry cash and the cash/reserve identities.

A repeated first-close timing probe with 100 opening bonds took 1.2173 seconds
for 1,000 settlements (about 1.22 milliseconds per settlement) on the final code. This is
an engineering throughput check on synthetic inputs, not a historical replay,
research acceptance or release gate. Existing public settlement still carries
exact fractions for coupon residuals and conserves the independent treasury cash
and central balance-sheet entries.
