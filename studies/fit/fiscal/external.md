# Foreign CAD working balances and sovereign investors

The integrated reference uses `stock`. The initial `portfolio` design remains a stress test. For both, the offered rate is the federal coupon. The outside rate is 2% and the expected annual change in CAD per outside unit is 0.25 times the opening FX level divided by last quarter's FX level minus 0.25. These are illustrative assumptions. Only new foreign bids use this currency hurdle. Principal renewal is a separate willingness assumption. Refusing all foreign bids stops renewals as well, while service on previous claims and the cash earmark remain.

In the reference, after the auction the desired liquid reserve equals the target fraction below times one tenth of the prior quarter's imports. Earmark one quarter of any positive shortfall as a fraction of that prior bill, applied to actual current import proceeds. This withholds at most 2.5% of receipts. With no prior imports, withhold nothing. Surplus investor cash can return to trade through reallocation. The stress version instead withholds the entire target fraction of each incoming payment, even if a large balance has already accumulated. Its implied withholding can reach 100% and stop exports.

This mechanism partitions the model's existing, single foreign CAD deposit into
short-term working cash and sovereign-investor cash. Both remain liabilities of
the same domestic bank. The partition creates no money and no foreign wealth.
It is separate from the foreign housing-title portfolio: no property proceeds,
housing earmarks or unmodeled foreign savings enter this pool automatically.
All cash amounts are integer nominal ticks. Rates are annual fractions.

The opening partition is explicit: `opening(cash, investor_bps=1000)` allocates
10% of the supplied deposit to investors. This is an imposed synthetic portfolio
assumption. Actual investor cash shares are unknown. Existing foreign sovereign
claims remain the responsibility of the fiscal opening inventory. Neither their
face value nor their anticipated service creates additional opening cash.

At the quarter's opening, `prepare` compares the offered annual coupon with an
outside return plus expected growth in CAD per outside-currency unit. Expected
CAD depreciation therefore makes CAD sovereign claims less attractive. This
must be an ex-ante expectation. The function never reads a later realized FX
rate or a historical fit residual. With default parameters, the target cash share
in basis points is

```
target = clip(1000 + trunc(10000 * (coupon - outside - expected_fx_change) / .04), 0, 10000)
```

The investor earmark moves 25% of its integer distance toward the target each
quarter. The change rounds toward zero. Favorable yields release working cash
into the investor pool gradually. Unfavorable yields release investor cash back
to trade gradually, permitting repatriation through purchases of Canadian
exports rather than an unmodeled overseas cash sink. Sub-tick gaps persist.
These target and adjustment rules are illustrative institutional assumptions,
not historical outcome calibration or external evidence of behavioral validity.

The plan exposes one **net new** integer `bid`, shared across federal and
provincial issues. In portfolio mode it is the investor cash after reallocation,
provided the coupon meets the outside/FX hurdle. Otherwise it is zero. It is a
maximum, never an instruction to clear a deficit. In the integrated auction, eligible principal can renew. Coupons are paid into cash after the bid and cannot fund the same auction. Pass the sum of
issuer allotments and actual service to `settle`, together with the plan bid.
Both the net-new limit and gross investor cash ceiling are checked. Fiscal
settlement must independently establish that debt-service payments are funded.
The helper does not authorize circular unfunded rollover or create payments.

Before trade, `trade_controls` returns spendable cash and the fraction of this
quarter's import proceeds to withhold from export purchases. In portfolio mode
this is the working earmark and target share. Imports credit that retained share
to the investor earmark only at trade settlement, for a subsequent quarter's
auction. Supplier constraints may leave additional working cash unspent. Existing
`public.trade.prepare` and `close` run on spendable cash, while the final actual
foreign deposit is always `external.settle(...).cash`. The trade engine's closing
working-cash result alone is not the full deposit. No ledger account should be
added for these earmarks.

Two controls restore pooled trade cash while retaining the new coupons and FX-adjusted hurdle. Use `pr18` and `pr18_same_fit` to reproduce the earlier financing rules. `exhaustion` uses a yield-sensitive bid of up to 20% of liquid cash and zero import cash buffer. `fixed_buffer` uses the same bid, followed by a fixed 10% withholding of
current import receipts. Both allow all remaining deposit cash to fund trade.
They do not carry a dedicated sovereign-investor earmark. A separate caller flag
can suppress foreign sovereign bidding in any mode. Cash already supplied by
imports may finance exports within the same trade phase in all modes.

Every mode reconciles the same deposit.

```
closing foreign deposit = opening foreign deposit
                        + actual sovereign coupons and principal
                        - actual sovereign purchases
                        + Canadian import payments
                        - Canadian export receipts
```

Overspending an earmark, negative or noninteger cash, invalid controls and bids
above the aggregate net-new maximum fail explicitly. There is no residual buyer,
external inflow plug or asserted deposit conservation tolerance.

The offline examples run from the repository root.

```
python3 -B -m unittest studies.fit.fiscal.test_external -v
```

The examples include the normal trade entrypoint, independent cash identities,
multiple-quarter persistence and controls, adverse yields and depreciation,
same-quarter funded service rollover, empty cash and deliberate violations.
They validate accounting and rule behavior only. They do not establish a
historical fit, economic identification or expert endorsement.
