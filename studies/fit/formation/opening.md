# Why two construction firms disappear before 1997

The run-in starts with the same ten firms and the same 1,074.946 billion ticks of deposits across three cash allocations. A tick is the model's nominal accounting unit. Moving cash from firms to households leaves the bank balance sheet total unchanged, but households cannot place the firms' equipment orders. The first customers to run short are the firms buying from the two construction suppliers.

These are simulated transactions at the earlier uniform fit, before the new parameter search. Zero drift and zero shock amplitudes apply to all eight transitions. The [historical inputs](prehistory.md) describe aggregate Canadian activity. They contain no evidence that the modeled firms existed or failed.

## What does Canadian liquidity buy inside the model?

The corporate survey reports cash of 14.94% of quarterly operating revenue in 1995 Q1. Across the two source populations cash is also 60.72% of a quarter's business payroll. The implied ratio of business payroll to corporate revenue is 24.6%. The simulated firms have payroll of 650 billion ticks for 969.893 billion in external sales, or 67.0%. The simulated economy lacks the gross intermediate sales and institutional detail necessary to equate these ratios. The revenue rule uses a common source population for numerator and denominator. Applying it gives firms just 0.223 quarters of payroll.

| Cash allocation | Firm cash, billion ticks | Implied payroll coverage | Q2 equipment orders denied for cash | Q2 equipment delivered | Q2 construction shipments | Active at split |
|---|---:|---:|---:|---:|---:|---:|
| Corporate cash / revenue | 144.885 | 0.223 | 160,544 | 30,491 | 2,494 | 8 |
| Cash / business payroll | 394.648 | 0.607 | 40,012 | 151,023 | 75,112 | 10 |
| Previous opening cash | 285.589 | 0.439 | 100,840 | 90,195 | 41,114 | 10 |

In 1995 Q2 each system requests 191,035 lots. The bank approves the requests, but the buyers must cover gross orders after reserving payroll and senior payments. They cannot use later collections or the eventual invoice deferral to make the initial purchase. Every order that clears this step finds supply. The construction shipment count includes self-deliveries.

## Why don't the invoices save the suppliers?

In the main opening, both construction firms have to repay operating lines out of much lower receipts than anticipated. The sweep consumes their closing cash. The remaining line balances stay in debt. In 1995 Q3 they collect every deferred invoice due, yet even the coupons exceed the collections.

| Billions of ticks | Larger firm | Smaller firm |
|---|---:|---:|
| Anticipated current receipts | 38.554 | 10.673 |
| Operating line drawn | 20.267 | 3.993 |
| Current sales paid at dispatch or final sale | 12.534 | 3.034 |
| Line repayment including residual cash | 12.535 | 3.035 |
| Q2 closing cash | 0 | 0 |
| Q3 available after invoices | 0.451 | 0.079 |
| Q3 coupon and scheduled principal | 1.807 | 0.569 |
| Unfunded service | 1.356 | 0.489 |
| Principal written off | 84.725 | 26.676 |

The default rule writes off outstanding principal immediately. No firm enters to replace either supplier. At the 1997 Q1 baseline, the two estates hold 74,377 inventory lots and 151,562 capital lots. The physical capital keeps wearing out. It cannot produce or be acquired by another firm. The rest of the economy must operate with the resulting supplier gap. This makes the cash sensitivity a test of the opening allocation **and** the consequences of an irreversible exit.

## Reproduce the trace

Use the ten positional directories from the [reproduction commands](methods.md#reproduce). The amounts below print in unscaled ticks and lots. In `cash_delta` the positive sign means cash retained by a buyer at deferral. Collection reverses this sign.

```sh
python3 -B - "$@" <<'PY'
import json, sys
from dataclasses import replace
from pathlib import Path
from studies.fit.formation import fit, model
from studies.fit.adaptive.model import receipt_totals
from studies.fit.continuity.finance import cash_delta

_, _, _, rule, basis, panel, _, _ = fit.inputs(*map(Path, sys.argv[1:]))
design = fit.design(rule, panel, basis)
previous = Path('studies/fit/continuity/calibration.json')
chosen = json.loads(previous.read_text())['fits']['uniform']['continuity']
p = fit.config(chosen['parameters'], basis)
for name in ('revenue', 'payroll', 'inherited'):
    run = model.history(p, replace(design, cash_basis=name))
    assert not run.failure
    seed, first, second = run.rows[:3]
    a, b = run.states[1:3]
    print(name, seed.book.firm, sum(d.requested for d in a.decisions),
          sum(a.limited), sum(a.denied), first.investment,
          sum(receipt_totals(a.shipments)[2:4]), sum(run.states[-1].active))
    for i in (2, 3):
        sales = first.quote*a.final[i] + a.receipts[i] - receipt_totals(a.claims)[i]
        bill = second.funding.due[i] + (first.book.debt[i]+99)//100
        funds = first.book.cash[i] - cash_delta(b.trade_paid)[i]
        print(i, a.credit.expected_receipts[i], a.bridge[i], sales, a.repaid[i],
              first.book.cash[i], funds, bill, max(0, bill-funds), b.losses[i])
PY
```
