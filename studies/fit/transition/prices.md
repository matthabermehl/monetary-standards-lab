# Unused capacity and active inventories

The production rule can make excess stock and unused capacity move together when both reflect weak sales. This probe measures the association and the resulting overlap in the wage and price signals. [Continuity production rule](../continuity/production.md) · [Formation price attribution](../formation/routing.md#how-the-shortfall-reaches-prices)

## The steady relation

Write `P` for capacity, `Q` for output, `F` for forecast sales after the growth factor and `I` for active inventories. With stable capacity and active firms, realized output equal to planned output, and the plan inside its caps, aggregation gives

```text
Q = .75 P + .25 F - .15 (I - .2 P)
e = I / P - .2 = 5 u + (.25 / .15) (F - Q) / P
u = 1 - Q / P
```

When sales and forecasts equal production, `e = 5u`. The factor of five comes from the 15% phased stock adjustment and the 75% capacity weight. A 30% inventory adjustment would imply a factor of 2.5. In the wage equation, subtracting `.003e` when `e = 5u` adds `−.015u` to the direct `−.025u` term. That is 37.5% of the raw combined wage response on the steady relation. Forecast errors, financing limits, changes in capacity, firm exits, caps and rounding can all move the simulated path away from this relation.

The wage quote at `t` uses `u` and `e` from the close at `t−1`. The denominator is that close's reported potential, as in the original wage rule. Inventories in closed estates are excluded. Negative `u` denotes output above potential and negative `e` denotes active stock below target. The structural probe applies the relation symmetrically.

## Wage quote controls

| Rule | Capacity term | Stock term |
|---|---:|---:|
| Raw | `−.025u` | `−.003e` |
| Structural | `−.025u` | `−.003(e − 5u)` |
| Orthogonal | `−.025u` | `−.003(e − βu)` |
| Slack only | `−.025u` | 0 |
| Inventory only | 0 | `−.003e` |

The structural rule retains direct capacity pressure and the stock response to departures from the steady relation. It subtracts the shared component once, inside the inventory term. Stock above target can still depress wages at full capacity. The two single-channel controls use the original coefficients.

The orthogonal control estimates `β = Σ(ue) / Σ(u²)` separately within each simulated history. The through-origin projection makes training residuals orthogonal to `u` in the uncentered inner product when evaluated at the fitted coefficient. This specification preserves the inventory signal when `u = 0`. Quotes in training use observations from earlier training quotes only. They use the structural slope of five until the denominator is positive. The coefficient is fixed after quote 67, including throughout the four intervening transitions and all 19 development quotes. Real-time residuals in training and frozen-coefficient residuals in development may still covary with `u`. Both residual definitions measure overlap conditional on the simulated path.

## Reported measurements

The diagnostic covers 67 training quotes at indices 1–67 and 19 development quotes at indices 72–90. For each window it reports mean unused capacity and stock excess, their centered correlation, both residual root mean squares, and the fraction of raw stock squared magnitude removed by each residual. A negative removal fraction means that the residual is larger in squared magnitude than the original signal. A zero denominator leaves the corresponding measurement undefined. [Implementation](prices.py)

The five controls are also evaluated on the same realized states. Their mean effects are in percentage points of the gross quarterly wage factor and log points of the unrounded quarterly price change, relative to a quote with both terms set to zero. Raw minus structural and raw minus orthogonal measure the extra pressure associated with the projected stock terms. These comparisons hold the contemporaneous state fixed and omit the induced feedback into output, financing or future expectations.

For a replay, the price attribution uses the wage terms recorded by the settlement engine. Each contribution is a difference between adjacent log levels. The five terms sum to the realized log price change, including when the replay changes the underlying economy. As in the original attribution, the report averages the rolling four-quarter totals over the 19 development dates. The same-state overlap columns use quarterly changes. [Original attribution](../adaptive/attribution.py)

A synthetic plant with 1,000 lots of capacity, 800 lots of sales and 1,200 lots of stock plans to produce 800 lots. Its raw wage factor falls 0.8 percentage points, with 0.5 from capacity and 0.3 from inventory. The structural rule leaves the 0.5-point capacity effect. Another 150 stock lots lower its wage factor by an additional 0.045 points. [Historical replay](README.md) compares both same-state measurements and runs with feedback.

```sh
../.venv/bin/python -B -m unittest studies.fit.transition.test_prices studies.fit.adaptive.test_attribution -v
```
