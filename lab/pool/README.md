# Term fund and segregated custody

The reference fund uses one B01 currency and exact integer settlement ticks.
It starts with zero cash and cannot issue money. The examples use one tick
per currency unit and invented accounts.

```sh
python3.12 -B tools/plan.py verify D03
```

A saver with 100 contributes 100, and the fund sets aside 10 for expected
costs. A binding 90-tick advance fits after the reserve, while a 91-tick
advance is rejected. After the 90-tick advance and a planned bill for 10,
the fund has no cash. A surprise bill for 7 then leaves a 7-tick unpaid
liability and a deadline breach. The pool and custody journals both replay
through the B03 cash ledger with the same opening stock.

## Settlement rules

- At quarter zero, each investor compares supplied exact offer and
  alternative values from the same decision date. The investor subscribes
  only when the offer strictly improves on the alternative and the amount
  fits current cash and the remaining opening-cash budget. The first
  accepted draw commitment closes subscriptions. Settled contributions set
  the investors' proportional shares. Refusals and unfunded loan requests
  remain visible in the journal.
- Available lending cash subtracts reserved draws and declared payouts,
  then the greater of expected remaining cost reserves and current unpaid
  invoices. Every cash move debits a named funded account. A disbursement
  starts the D01 loan schedule. Service takes verified earnings and the
  named borrower's cash above supplied protected spending. The caller
  supplies a service event for each active loan quarter.
- Draws, invoices and declared payouts are binding through their named
  deadlines. At a close, the fund records every missed obligation with the
  first detected shortfall. An expired draw's cash reservation releases
  while the unpaid commitment stays in the audit. Paying an invoice or
  declared payout late preserves the recorded breach. Actual payouts from
  net collections are variable and carry no guarantee. Payout ticks are
  distributed by largest remainder, breaking ties by account ID.
- At the terminal close, a named buyer's actual payment funds a claim sale.
  An unsold face contributes zero proceeds. Face, any sub-tick D01 carry,
  funded recovery and the unrecovered posted face are disclosed. Previously
  declared payouts retain priority over invoices. Residual cash goes to
  investors after costs. Unpaid binding costs remain liabilities and reduce
  the consolidated terminal value. The terminal report and all cash
  movements can be posted only once.

`lab.pool.custody.Custody` preserves individual titles in segregated cash
and returns the titled balance on redemption. Fees debit the named
investor's title and pay a named provider. `matched_custody` repeats actual
fund contributions on the same dates from the same opening cash path.
`matched_value` applies one exact basket-price path to both arms and counts
terminal cash and unpaid costs once. It requires investor accounts to be
distinct from borrowers, cost and fee providers, and terminal purchasers
so that operating transfers stay outside the investor funding stack.

These are serial accounting references. The caller supplies B04 phase
timing, borrowing and subscription decisions, and realized cash
counterparties. Cash entries are ordered by stamp and carry B03-compatible
source, destination and integer amount information. The fund owns the D01
receivables and its commitments. It does not supply bank liquidity, buyer
budgets, loss recovery estimates, offer pricing, or custody risk assumptions.
