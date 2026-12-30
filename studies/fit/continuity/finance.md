# Opening working capital

The model begins with existing firms, installed capital and a matrix of prior
capital-goods deliveries. The two diagnostic switches treat supplier payment
terms and an existing bank commitment separately. All values on the trade
ledger are exact nominal ticks. Each buyer row and seller column represents
one matched payable and receivable. Self-delivery remains a physical
transaction without a financial claim.

## Supplier payment terms

At the imposed opening, treat up to one quarter of each off-diagonal
delivery's value at the opening quote as unpaid. Reverse the corresponding
cash settlement in the existing book. A seller can reverse only cash
above its scheduled bank coupon and principal installment. If its cap
binds, share it across the buyers in proportion to their intended
deferrals using the existing integer allocation rule. This reconstructs
the cash and claims associated with the same historical delivery. It
changes the allocation of firm deposits and leaves total deposits, bank
debt and bank equity at their inherited values.

At the next opening, mature the preceding quarter's claims at their original
face value. Each buyer pays from its own opening cash after reserving its
senior bank installment. It allocates inadequate cash proportionally to its
maturing invoices. The allocation uses the buyer's cash before any incoming
collections. A chain of buyers therefore cannot pay itself merely by
simultaneously expecting incoming cash. Payment moves deposits between firms.
The lender services loans and determines defaults on the resulting book.
The diagnostic uses a final settlement at maturity. Any unpaid face amount
is a recorded seller loss and matching cancellation of the buyer's payable.
It produces no cash transfer. A past delivery contributes neither new
production nor investment when its claim matures.

The usual market still requires cash for each gross current order when
allocating scarce goods. At dispatch, the seller defers one quarter of the
gross payment for a delivered order, rounded down to the tick. The buyer
keeps that fraction of its deposits and owes the same amount next period.
The seller receives the remaining payment and holds the matched claim.
Unsupplied orders create no claims. Deferral never exceeds the supplier's
actual dispatch proceeds. This convention tests settlement timing without
using firm promises to relax the current market's cash screen. It models
one quarterly maturity and omits further arrears, late interest, collection
expenses and bankruptcy recoveries.

## Existing operating commitments

For each seller, establish the conditional lender commitment at the opening
from the prior deliveries and renew it from actual closing shipments each
quarter. The ceiling is one quarter of cash paid at dispatch by external
business customers. The opening commitment uses the reconstructed opening
dispatch cash when trade credit is active. Final sales support expected
collections but do not create a business-customer commitment. New
commitments exclude self-delivery, outstanding receivables and collections
of old invoices.

Before the current payroll, an active firm can request a draw for the
ordinary timing gap between wages, reserved supplier payments and cash.
Recheck its ceiling against buyers still active after the indicative term
quote. Limit the incremental
commitment and the ordinary loan together to the existing bank collateral
ceiling, after deducting the entire term target. The ceiling continues to
include plant and the bank's original sales-based collateral allowance. Expected new-cycle cash under this
rule is at most half of the last observed final and eligible dispatch cash,
capped by the current prospective stock available for external sales. A
draw and scheduled debt service must fit that forecast. For the original
current-order estimate, discount the part attributed to current external
orders by the new deferral rate when supplier payment terms apply. The
ordinary and continuing estimates cover the same new cycle. Test the
combined draw against one estimate of new receipts. An incremental
commitment can raise the draw above the ordinary amount, up to its dated
ceiling. The bank does not sum alternative estimates or pledge old claims.
A facility that supports no effective increase leaves the ordinary quote
intact.

The existing bank books one origination, subject to the existing collateral,
capital and reserve constraints. The draws carry the same sweep and loss
rules as the original operating line. A commitment does not post cash or
debt until the bank actually funds a draw. Expected new sales can fall
short and anticipated receipts can remain unpaid. The same rules, prior
delivery record and accounting apply in F, B and K. Only the inherited
institutional differences in bank funding and monetary signals vary by arm.

The fractions above are conservative diagnostic assumptions, not fitted
Canadian payment terms or estimated proceeds in default. The supplier-credit
switch preserves opening aggregates but can change firm liquidity and
bank losses. The commitment switch preserves the original settlement
timing when used by itself. This design gives no automatic recovery
of the historical GDP path.

## Reproduce

```sh
python3 -B -m unittest studies.fit.continuity.test_finance -v
```

The tests exercise nominal conservation, constrained opening reclassification,
senior bank service, nonpayment and expiry, simultaneous cash constraints,
invalid claims, pre-payroll credit, lost customer eligibility and exact
B/K funding equality.
