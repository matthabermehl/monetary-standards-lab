# J02 currency and regional evidence

From the repository root with Python 3.11 or later:

```sh
python3 -B tools/plan.py verify J02
```

The fixture uses one invented input-output vintage and three synthetic regions. North supplies finished goods, South buys them and uses ore to produce, and the rest region ships ore and funds a named loan. The same opening quantities, purchasing requests, loan terms, lagged shocks and delivery interruption run under national fiat (N), common fiat (F) and a fixed-base union (B). Opening exchange is at parity. N trades two national units. F and B use one common unit.

| Synthetic outcome | N | F | B |
| --- | ---: | ---: | ---: |
| North opening annual policy rate | 2.25% | 3.25% | No policy rate |
| South and rest opening annual policy rate | 3.75% | 3.25% | No policy rate |
| Goods delivered out of six requested | 5 | 6 | 6 |
| South principal at quarter 1 close, before service (quote ticks) | 16 | 8 | 8 |
| South coupon paid at maturity, in contract ticks | 0 | 1 | 0 |
| South principal left in arrears, in contract ticks | 8 | 3 | 2 |

In N, the funded reserve seller exchanges two base ticks for four quote ticks. South then has ten ticks in North's invoice currency, enough for five goods at two ticks each. The price of one base tick rises from one to two quote ticks. South's unchanged eight-tick principal therefore marks at sixteen quote ticks. In each regime, the rest region's interrupted ore sale ships zero and receives zero. When the route reopens, two paid ore units support four units of South's output.

## Clearing and policy

- `RegionalWorld.exchange(when, orders, controls=...)` takes named `FXOrder` intents with a positive base-tick quantity and a limit. The price measures quote ticks per base tick. At a price of `p/q` in lowest terms, one lot delivers `q` base ticks and `p` quote ticks. Sizes and funding limits use whole executable lots. Output retains the original request and residual quantities.
- Each wallet chooses one side per window and shares one gross outgoing budget across its orders. A declared `controls[(region, reserve_flag)]` caps that wallet's outgoing ticks for the window. Reserve orders use segregated, prefunded reserve wallets. They can trade with a private wallet in the same region. Opening gross balances fund both legs of every match.
- The grid price that clears the largest funded base volume wins. Ties prefer the closest prior quote, then the lower rate. Execution gives priority to more aggressive limits and prorates a marginal price tier by funded size. Whole-lot remainders follow order ID. Both currency legs post together through B03. No executable trade leaves the previous quote stale and all requests unfilled. The stale price can value a balance sheet, but carries no execution commitment.
- `open_policy(when, releases)` uses the F02 rate rule on the latest observation period common to the area for each series. It uses only published, lagged measurements and declared population weights. N has separate currency areas, F uses all regions together and B has no issuer policy rate. The comparison starts with named allocations and fixed outstanding base in each denomination. N and F carry matching fiat issuer liabilities. The reserve intervention spends existing balances.
- `fund_debt` draws principal from the named creditor's actual wallet. `service_debt` is caller-scheduled. It assesses coupons through the service date up to maturity, collects coupons before matured principal, and carries unpaid amounts. The current quarter can start with policy; an outstanding fiat debt prevents the clock from skipping an unposted policy quarter needed for coupon accrual. Foreign principal is marked at the actual last FX quote, with revaluation measured against the draw quote for the same face. B's private debt uses the contractual spread without an issuer benchmark.
- A `snapshot` reports both sides of bilateral principal and assessed unpaid coupon exposure, gross cash and reserve wallets by currency, and separate issuer liabilities. Bilateral net claims cancel in the world. These claims are a narrower measure than a consolidated national external balance sheet. Each region's current account includes delivered trade and assessed interest. The currency-specific financial position also includes net FX flows. FX and trade never supply a residual source of funds.

## Common regional vintage

Supply `Vintage`, its `Geography` source-to-region concordance and its named `Recipe` inputs and output per batch. All source codes must map to known regions and have rows in the same synthetic vintage. The rest region is an explicit member with opening inventories, wallets, trades and claims. There are no observed country estimates in the file. Producers use integer physical input ticks, capped by available inventory. `trade` posts paid delivery using the seller's currency. A route interruption leaves both the physical shipment and payment at zero and reports the unmet quantity. Region-level inventory and cash identities are checked on every requested snapshot.

This exercise compares mechanisms on a bounded synthetic tape. It uses fixed quoted goods prices, one prefunded FX window at a time, atomic goods delivery and no new settlement issue. It supplies no evidence for extrapolation to observed countries or a world aggregate. Endogenous prices and wages, issuer balance-sheet expansion, market-depth estimation, calibration and transport margins remain outside this fixture.
