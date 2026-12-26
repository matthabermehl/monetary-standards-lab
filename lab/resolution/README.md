# Runs and bank resolution

Run the synthetic examples from the repository root with Python 3.11 or later.

```sh
python3 -B tools/plan.py verify E04
```

The examples use one currency with one tick per unit. Bank 1 opens with 20
reserves, 90 loans, 100 deposits and 10 of equity. Alice requests 30 in cash.
E03 pays her 20 and reports 10 unpaid. Without a funded buyer, the result is
a freeze with 10 of book equity. When buyer 5 pays 10 for the loan carried at
12, Alice receives her remaining 10. The buyer acquires the 12-tick face
against the same borrower and books a purchase cost of 10. Bank equity is 8,
loans are 78 and deposits are 70. No reserves remain, against a requirement
of 14. The bank remains on prudential hold.

## Running the treatment

- Supply signed cash redemption requests to `clear_run`. E03 executes the
  wave in ascending priority and payment ID when reserves are scarce. Only
  the named depositor can request cash from their demand account. The
  forced-wave treatment supplies those requests directly. The strategic
  treatment submits the requests returned as withdrawals by `decide`. The
  expected fraction paid by waiting is one minus (disclosed losses plus
  earlier queued ticks) divided by disclosed demand deposits, plus the
  supplied common signal, bounded to zero through one. Withdraw if par
  less switching cost strictly exceeds that value times the requested
  ticks. Ties wait. A disclosure must predate the decision. The caller
  publishes prior wave outcomes, chooses the signal and priority rule, and
  specifies how depositors anticipate immediate settlement.
- Pass the actual latest E03 wave and a later clearing-authority stamp in
  that quarter to `resolve_wave`. Its pre-run snapshot reverses the wave's
  postings. Its opening snapshot uses the live accounts and reconstructs
  bilateral positions from their E03 claim IDs. Separate resolution books
  hold the closing balances, original E03 request statuses and new cash
  movements. Remaining requests are reservable only against the named
  depositor's executable claim, once in E03 priority order. An oversized
  order retains its full requested and unpaid quantities in the audit.
  Only the backed part can be frozen or trigger a sale.
- Resolution cash movements reuse E03's internal account availability
  check for both sides. This includes holder lifetime and the actual
  issuer liability, even when a zero-opening settlement account has no
  claim posting in the earlier journal. Cash balances and restrictions
  stay on the separate resolution books.
- If the bank has an available E03 funding line, draw it through E03 before
  clearing the run wave. Resolution bids rank by descending price, then
  stable bid ID. An indivisible claim sells only against the buyer's
  available cash and the same underlying debtor stays liable for its face.
  An absent buyer or insufficient cash leaves the claim and cash in place.
  Liquidity sales stop once enough cash is available to retry the queued
  residuals. A voluntary existing shareholder may contribute identified
  cash. The accounting tracks the contribution as owner funding with no
  repayment promise. A bank known to be insolvent enters resolution with an
  empty cash withdrawal wave.
- A dedicated insurer starts at zero and pays on liquidation. Every tick
  it holds at the run must come from a dated E03 cash transfer tagged
  `insurance_premium`, paid by a named depositor before the run. The per
  depositor cap applies across all their remaining demand claims, and a
  short fund pays in proportion to capped coverage, with largest-remainder
  rounding. Each tick paid transfers an equal claim at the original rank
  to the insurer. The premium balance and later subrogation recoveries
  remain visible in the named insurer account.
- Terminal liquidation requires funded realization or legal discharge of
  all remaining bank-held financial claims. The estate pays creditor
  ranks in ascending order, pro rata by face within each rank with largest
  remainder and claim ID as the tie-break. Owners receive the cash that
  remains after the last rank. Use E03 account seniority to specify the
  synthetic ordering. Supply the creditor and owner cash accounts when
  they have payouts. A liquidated withdrawal remains in the request
  history with its pre-waterfall unpaid quantity. Its deposit, including
  any insurance payment or shortfall, closes through the linked creditor
  positions. The unpaid request creates no additional estate claim.

The worked recovery uses a sole D02 secured loan of 100. A funded collateral
sale of 80 pays 5 of costs and sends 75 to the lender through E03. The
borrower's 25-tick discharge removes 10 of equity on the E03 books before
the resolution wave. The liquidation then removes 6 of junior creditor
value and leaves 9 of losses for uninsured depositors. In the D03 comparison
the investor who contributed 100 receives variable liquidation proceeds of
75, bearing the full 25 loss. Demand redemption requires an E03 demand
deposit. A term unit has its own D03 payout and invoice rules.

This reference covers one bank, one currency and one selected resolution
wave. Calling resolution more than once creates alternative branches from
the same E03 entry. The caller selects a single result, applies the freeze,
insolvency or prudential hold to subsequent originations, and owns further
integration or durable posting. Supply the operative E03 floors if they
differ from the example's 20% reserve and 10% capital ratios. The clearing
caller authenticates all later bids and funding, verifies participant
lifetimes and legal authority, supplies any dated collateral information,
and coordinates prior workout and sales costs. Claim assignment preserves
the underlying contract ID and borrower. Any real lien transfer and
collateral-specific priority belong to the caller's legal treatment.
The examples hold other assets at their carrying values. The treatment
contains no market calibration, issuer rescue, or cross-bank insurer
assessment. All units and actors in these cases are synthetic.
