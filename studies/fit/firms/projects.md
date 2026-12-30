# When does a project disappear?

Each firm keeps two queues in [projects.py](projects.py). Proposed investment up to current physical wear is replacement. Any excess is expansion. Once deferred, lots retain their type and original proposal quarter. These are intentions, with no invoice or installed capital until delivery.

## Return and decision

The expansion return is an illustrative expected annual operating return net of costs before debt service. In decimal units it equals `0.08 + 0.10 × sensitivity × confidence + 0.10 × (impulse − 1)`. Only extraction uses the lagged WTI multiplier. Other buyers use one. Confidence responds to lagged sales volume relative to potential. The sensitivity comes from the [previous study](../network/README.md#how-investment-propagates). Replacement earns an assumed extra four percentage points for avoiding downtime. These terms are scenario choices. We have no project-level cash-flow estimates.

The annual hurdle is six percent plus the real producer base rate relative to one percent and the bank spread relative to 1.5 percent. The real rate uses expected inflation in the price per physical lot. The bank quotes its spread after the current funding round and applies it to next quarter’s coupon. Compare the return minus the hurdle rounded to twelve decimal places, as for annual rate quotes.

1. Firm failure cancels all intentions. Otherwise waiting lots expire eight quarters after proposal. A return shortfall strictly exceeding four percentage points permanently cancels live intentions.
2. A smaller positive shortfall holds all live lots. If returns cover the hurdle but news is adverse, defer `round(proposed × (1 − exp(sensitivity × confidence)))` new lots and leave older ones waiting.
3. With an adequate return and nonnegative news, release a quarter of the old backlog within each type, rounded up, oldest first. Resubmission never resets age.
4. Apply the buyer authorization limit and [clear orders](market.md). Requests exit the queue, including those refused or unfilled. The next plan remembers actual investment. A new proposal for similar work does not restore a cancelled order.

For each type the opening backlog plus new proposals equals the closing backlog plus cancellations, expiries and requested lots. The sum of authorization denials, cash shortfalls, supplier shortages and deliveries equals requested lots.

## Paired checks

In `single_return` all proposals enter the expansion queue. In `keep_waiting` a surviving firm can hold intentions indefinitely, including on severe return shortfalls. A failed firm's projects still end. The first control checks sensitivity to the replacement premium and queue split. The second removes expiry and permanent return-based cancellation together. Both hold the fitted macro parameters fixed.
