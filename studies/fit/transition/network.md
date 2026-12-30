# Switching equipment suppliers after a closure

Buyers may redirect equipment orders to operating external suppliers with which they already have a link. A closed route qualifies for redirection after two consecutive prior closes with the supplier inactive. A substitute has to be operating and have made external equipment deliveries in both prior quarters. The same rule can run through the prehistory and in every monetary arm. Turning it off preserves the original order matrix and incurs zero switching cost.

The [one-time routing experiment](../formation/routing.md) identifies equipment purchases affected by closures. The quarterly rule here uses the same underlying supplier weights to identify compatible routes. The qualification time, capacity and cost below are fixed experimental assumptions. They have no empirical calibration.

## Lot accounting

- Split each current approved order using the original supplier weights. Keep the resulting self-supply quantity fixed. Only orders pointing to a qualifying closed supplier can move.
- Each substitute can take additional orders up to the smaller of half its opening inventory and one quarter of its previous external equipment deliveries. Both quantities round down to whole lots. This allowance is shared by all buyers. Current-quarter defaults can exclude a substitute before it receives orders. A slot that reopens can receive its original orders again.
- Each buyer proposes to eligible substitutes in proportion to the original external weights. Oversubscribed sellers ration proposals in proportion to their sizes, with largest remainders tied by firm order. Buyers can propose residual quantities to other qualified sellers with spare capacity. Any balance keeps its original failed supplier. This allocation produces the same per-lot requests for credit assessment and for clearing.
- The substitute consumes one equipment lot for every 20 planned redirected lots, rounded up per seller per quarter. The goods represent stock used for retooling before settlement. The expense is incurred when the new order is prepared and can precede an order being cut or going unfilled. The capacity rule leaves room in opening inventory for both the cost and the reserved additional lots.
- Cash and available physical stock still constrain delivery in [the equipment market](../adaptive/market.py). Actual sales exclude the consumed lots. A physical balance reconciles opening stock plus production with deliveries, switching losses and closing stock.

## Reproduce the synthetic checks

From the project checkout, run the module with the checkout's Python interpreter.

```sh
../.venv/bin/python -B -m unittest studies.fit.transition.test_network
```

The fixture checks delayed qualification, shared stock limits, unused failed links, restarts, costs, cash cuts and disabled switching. It uses synthetic quantities and exercises the same market clearing used by the transition simulation.
