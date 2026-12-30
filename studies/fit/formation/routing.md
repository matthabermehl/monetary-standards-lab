# What happens if buyers stop ordering from closed firms?

**Switching suppliers at the opening brings inflation closer to Canada. It also raises GDP growth and investment well above the historical figures.** This separate exploratory test follows the observed uniform price failure. The [original search](search.md) and [main results](README.md) retain the earlier supplier rules. No new setting was fitted or selected on the basis of this test.

## Locate the missing equipment

The [two construction firms](opening.md) never reopen. The [equipment market](../adaptive/market.py) allocates each buyer's approved orders across a fixed list of suppliers. It reduces external quantities to what opening cash can cover. A supplier with insufficient stock, including an inactive one, leaves the remainder unfilled. There is no second round. Customers pay only for deliveries. Household and public orders can move to other stocked sellers.

The [audit](routing.py) reconstructs financed orders with a separate largest-remainder allocation. It preserves self-deliveries when applying buyer cash cuts, checks each supplier against actual shipments and reconciles every buyer's totals. The following counts pool 128 histories × 19 quarters, covering 2015 Q1–2019 Q3. They are equipment lots in simulation units.

| Fiat orders | Uniform | Downturn |
|---|---:|---:|
| Requested | 497,363,216 | 498,655,699 |
| Removed by purchase limits | 64,741,793 | 65,330,346 |
| Denied for buyer cash | 1,471,470 | 1,336,138 |
| Delivered | 234,859,803 | 235,363,651 |
| Funded but unfilled | 196,290,150 | 196,625,564 |
| Of which sent to inactive construction firms | 196,290,150 | 196,625,564 |
| Unfilled share of delivered plus unfilled | 45.53% | 45.52% |

The comparable Bitcoin shares are 47.06% and 47.07%. The gap arises after financing. A buyer may still need to demonstrate that it has cash to place orders that will never ship. This affects the working capital required even without payment for missing lots.

## How the shortfall reaches prices

In uniform fiat, operating firms produce at 75.9% of potential on average. Inventory held by active firms exceeds its target by 1.203 quarters of potential output. Under the payroll cash alternative all ten firms remain active, utilization averages 95.0% and excess inventory averages 0.245 quarters. The price calculation excludes both failed firms' inventories. No payroll shortage occurs in the main uniform development window.

Sales forecasts and inventory jointly enter the [production plan](../continuity/production.md). With steady capacity and sales close to output, the rule implies that stocks above target as a fraction of potential are about five times the unused capacity fraction. The price rule responds to both. Lower prices then influence learned inflation. The two adjustments reflect related conditions.

| Contribution to four-quarter CPI, annual log percentage points | Main uniform fiat | Payroll cash |
|---|---:|---:|
| Expected price change | −0.184 | +1.272 |
| Relative unit cost | +0.315 | +0.051 |
| Unused capacity | −1.540 | −0.327 |
| Excess inventory | −0.925 | −0.194 |
| Cost shocks and rounding | +0.025 | +0.025 |

These are sequential accounting contributions. Each price change already incorporates the economy's feedback. The log contributions sum to the average log price change, which differs from the ordinary percentage rate.

## A one-time switch at 1997 Q1

Keep the original cash scale, operating history, writeoffs, surviving firms and financing rules. At the split only, remove already closed firms from each buyer's equipment weights when another existing route is available. Preserve the other suppliers' relative weights. When none remains, retain the original route. Apply the same new matrix to expected invoices and actual clearing. Retain the historical exposure estimates. The rule allows more self-production where it was already feasible. This can reduce the need for external purchase financing. It imposes no search, retooling or contracting costs, so it is an optimistic substitution assumption.

| Economy and shock law | Quarterly consumption | Quarterly GDP | Growth gap | Four-quarter CPI | Investment per worker, 2014–16 |
|---|---:|---:|---:|---:|---:|
| Canada | 0.540% | 0.422% | +0.118 pp | 1.652% | −10.84% |
| Uniform fiat, unchanged | 0.916% | 0.800% | +0.115 pp | −2.281% | +1.24% |
| Uniform fiat, switch | 1.308% | 1.242% | +0.066 pp | +1.215% | +8.78% |
| Downturn fiat, unchanged | 0.914% | 0.778% | +0.136 pp | −2.377% | +0.57% |
| Downturn fiat, switch | 1.323% | 1.244% | +0.079 pp | +1.145% | +9.61% |
| Uniform Bitcoin, unchanged | 1.138% | 1.102% | +0.036 pp | −8.817% | +7.79% |
| Uniform Bitcoin, switch | 1.176% | 1.261% | −0.086 pp | −8.305% | +22.84% |

Under both laws and all arms, all funded equipment orders are filled in the switch case and the payroll cash case. Bitcoin and the separate fixed-stock twin match. The price response differs sharply across monetary regimes. The historical fit still fails, so this test cannot support a monetary ranking. It shows the importance of who can supply equipment and who must pay for it.

The [supplement](routing.json) contains totals and outcome summaries. It reuses 128 matched worlds for each of two laws, three economies and three scenarios. The main and payroll cases overlap the main study. Only the switch adds a new scenario. Reproduce all 2,304 histories after setting the ten positional directories in the [main instructions](methods.md#reproduce).

```sh
python3 -B -m studies.fit.formation.routing "$@" --jobs 3 > "$scratch/routing.json"
```
