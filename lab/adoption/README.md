# J03 · Adoption and institutional exit

Run the synthetic transition cases from the repository root.

```sh
python3 -B tools/plan.py verify J03
```

| Experiment | Result |
|---|---|
| Multiply every financial tick, both unit scales and the executable lot quantum by seven | The same purchases, votes, losses in baskets and ownership shares result. Every cash leg scales by seven, including fractional-rate reserve trades. |
| Compare a notice in quarter 0 with a surprise switch in quarter 1 | An informed household pays 6 legacy ticks to an existing owner for 3 adopted ticks. It buys two essential units after adoption. The same household in the surprise case holds the legacy cash and gets zero units in the adopted-only window. The ten adopted ticks already exist in both cases. |
| Redeem at two legacy ticks per adopted tick with four legacy ticks in reserves | Existing coin holders tender eight ticks and receive settlement for two. The reserve holds the two acquired adopted ticks. The remaining six have no funded redemption. |
| Allow private IOUs and vote after rationing | A buyer receives two services for an eight-tick bill. It later pays seven and the merchant writes off one. A majority votes to return to legacy invoicing, using a named public wallet to pay a two-tick switch cost. The loss and household outcomes continue after exit. |
| Add a household born in quarter 2 | A named account funds its inheritance. It enters the service denominator from birth and acquires no allocation of opening balances. |

## Clock and accounts

`replay(Scenario(...))` takes immutable opening wallets, household cohorts, inherited claims and quarterly quotes, budgets and physical supply. `redenominate` transforms the same scenario while preserving the original economic settlement quantum. Each quarter opens with funded transfers and debt service, then clears a private FX auction, a reserve window, essential service and the exit vote. Both currencies conserve their own opening stocks throughout. Opening positions and dated journals let a caller rebuild gross cash, accepted payments and all remaining obligations. The adopted stock belongs to named owners throughout. The ownership trace includes every wallet, including official reserves, and reports top share and the sum of squared shares.

J02's prefunded auction clears the private exchange in whole lots using existing cash in both legs. Notice-dependent orders are dormant until policy publication. Posted orders and informed participation are a declared behavioural tape. A stale private quote remains a mark for wealth, with no execution commitment. The official reserve window is separate. It buys adopted assets at the announced rate up to its legacy cash less the reserve floor. The stress calculation uses only live tenders backed by existing coins and executable at the announced lot size. An unfunded tender or a fractional residual cannot trigger exit. A zero-funded reserve match, a closed window and a window with no valid tender have separate traces. Neither a stale mark nor a vote provides funding.

Cash gifts are transfers from named accounts, including inheritances to people at or after birth. An inheritance row does not model a death, a probate estate or succession of claims. Household service uses stated per-person need and dated physical supply in fixed account-ID order. Adoption can open a dual-invoicing period. Buyers use adopted cash first during that window, then legacy cash. Paid orders consume actual supply. No asset valuation feeds service or productivity.

## Contracts and exit

Legacy loans keep their original face, converted loans use the announced official rate with any stated haircut, and indexed loans keep the unpaid fraction of a real basket. The indexed contract settles at the posted price in the active invoice currency. Converted debt stays in adopted ticks after exit. Every conversion, part-payment and write-off records the same debtor and creditor with the retained or successor claim. The signed conversion adjustment uses the official rate and includes executable tick rounding. Welfare values cash and claims in legacy baskets using the last private FX mark, which can differ from the official rate. A payment or write-off before a new private auction uses the opening mark for its dated event. Closing wealth uses the last available mark. Rounding is recorded separately at cash settlement.

A merchant that posts an IOU option during reserve rationing offers services at a disclosed discount to promised legacy face. A household already unable to pay for remaining services accepts only if its stated willingness exceeds the face per service and the credit limit has room. The service draws from the same physical stock. The IOU adds matching unsecured claims and no settlement cash. The due date, actual recovery, write-off and shortfall stay in the record after abandonment.

The vote compares each household's affordable services under continuation and a switch using remaining cash and the current posted prices, up to its stated need. Continuation is automatic in the committed arm. The voting arm requires reserve stress and a strict majority of living people. A binding switch cost needs the full amount in a named payer's available legacy wallet and a live supplier. An approved switch changes invoicing and suspends the official reserve window from the next quarter. Existing cash, privately traded assets and contract rights keep their owners. Outcomes remain assigned to the original path.

These cases keep physical opportunities and quotes exogenous. They do not estimate portfolio demand, political preferences, mortality, tax evasion or productivity spillovers from I04. They do not model the backstop or policy options of a complete monetary authority. Welfare here is household essential shortfall and marked net worth, with cohort and person counts retained through the horizon.
