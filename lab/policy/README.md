# Fiscal and standing-rate operations

Run the synthetic settlement examples from the repository root with Python 3.11
or later and the standard library.

```sh
python3 -B tools/plan.py verify F02
```

The examples use one tick per unit and four quarters per year. A 2% published
inflation rate and zero output gap hold the policy rate at 3%. The first
decision after published inflation rises to 3% is 3.375%, an increase of 0.375
percentage points. Later revisions and observations of the decision quarter
are ineligible. The policy result includes the two releases actually used.

The treasury requests 25 ticks in one auction. Two bids share a wallet holding
10, and another buyer pays 10. The treasury receives 20 and issues 20 in par
bonds. Its subsequent attempt to sell another bond to the now-unfunded buyer
raises zero. At maturity, the 20 cash pays 2 interest and 18 principal. Two
ticks of principal and a three-tick unemployment payment stay due to their
original creditors.

In a separate example E03 issues 100 reserve ticks against a 100 claim and
pledged equipment, then retires 110 reserve ticks on payment of principal and
coupon. Reserve remuneration costs 2 ticks across the two quarters after
fractional carry. The issuer pays those 2 from an existing deposit at a
different bank, increasing the recipient bank's reserves and equity by 2
without increasing base stock. The issuer has 8 ticks of net earned income
available for remittance. It transfers 8 to the treasury from the same
deposit. Both the earnings test and actual funding must pass.

## Integrating a quarter

- Use `RateRule.decide` with a B01 decision stamp, the previous annual rate,
  and `Release` records bearing the observation quarter and publication stamp.
  Select the most recent eligible observation and then its latest available
  vintage. Both series need an eligible release. `FiscalRule` can supplement
  proportional labour tax with a response to published prior-quarter debt/GDP.
  The caller supplies paid wages and unemployment eligibility and uses
  `FiscalRule.benefit_ticks` to compute a whole-tick benefit from insured wages.
- Create `FiscalBook` with the treasury's designated direct E03 cash account.
  Call `collect_taxes` with uniquely identified settled wages or to retry
  existing tax claims. `receive_transfer` accepts named, authorized outside
  fiscal inflows. `auction` takes signed bids, a maximum acceptable coupon and
  one future maturity. It allocates at par by ascending coupon and bid ID,
  within shared wallet and settlement-reserve limits. It creates a privately
  held bond only for settled ticks. Nonbank investors hold bonds in
  `FiscalBook.bonds`. Include those positions when computing their wealth from
  E03 balances. The treasury and monetary issuer have separate cash paths.
- Call `FiscalBook.service` with public bills for benefits, purchases and
  rescues. It also schedules quarterly bond coupons and bullet principal.
  The default order is interest, principal, benefits, purchases, then rescues,
  with oldest due first and stable ID breaking ties within a category. A
  different declared category order is supported. Delayed payments retain
  their original dates and creditors. Service before closing the quarter's
  statements. The caller supplies any tax-policy changes, settled remittances
  and fiscal inputs before clearing bills when it wants those receipts spent.
- Create `IssuerBook` with the issuer actor, a remittance source and a mapping
  from remunerated reserve accounts to issuer-owned funding wallets. At the
  opening phase, call `open_quarter` to set the rate and snapshot those reserve
  balances. Call `pay_reserve_interest` before closing the quarter. This accrues
  expense once on the opening balances and carries unpaid whole ticks and
  fractional entitlement. An issued-currency example uses existing deposits
  and a different funding bank from the paid reserve holder. An absent or empty
  eligible reserve set is valid.
- `open_advance`, `draw_advance`, `service_advance` and `close_advance` call the
  actual E03 collateral and facility methods. Name the existing E03 claim and
  collateral in a `CreditLine`. A single authorized draw carries a fixed coupon
  equal to that opening policy rate plus a nonnegative spread. Interest begins
  in the quarter after the draw and stops at maturity. At maturity the ledger
  attempts the full outstanding principal after paying coupon. Early repayment
  is also possible. E03 issuer funding creates and retires base, and fixed-stock
  funding must come from a real counterparty wallet. E03 enforces the haircut,
  owner, claim parties and exclusive pledge.
- `set_advance_allowance` marks a dated issuer valuation loss. The issuer's
  adjusted equity and earnings reflect the allowance while E03 carries the
  legal claim and collateral. Repayment releases any allowance above remaining
  principal. `remit` uses cumulative earnings since the supplied opening state,
  after reserve accrual and allowances. Positive opening net worth is excluded
  from the earnings calculation. Remittance requires both no unpaid accrued
  reserve interest and successful E03 settlement from the named funding wallet.
- Read `journal`, `bonds`, `bills`, `advances`, and the books' `reconcile` results
  for dated flows. `IssuerBook.public_position(fiscal)` reports separate and
  consolidated balances, eliminating treasury holdings of the issuer's own
  settlement liabilities. Principal in arrears remains part of outstanding
  bond principal and is counted once in the consolidated position.

The coordinator authenticates the inputs and gives every operation a strictly
increasing stamp and a unique event ID on the shared E03 ledger. Fiscal waves,
quarter opening, reserve remuneration and remittance use the E03 clearing
actor 0. Facility operations use lender or borrower authority as required by
E03. Each command creates one E03 event, possibly with zero postings.

The coupon conversion uses the 50-digit quarterly factor from D01. Accruals
carry fractions across quarters. Periodic amounts floor to whole ticks.
Maturity and early full payoff use nearest-integer, ties-to-even rounding and
record the final adjustment. The fixture assumes zero late interest after
maturity and no bond transfer, automatic refinancing, legal discharge of open
facilities, direct issuer financing of fiscal deficits, or endogenous changes
in tax and spending eligibility. This is a serial policy reference with
prefunded reserve remuneration and supplied funding, bids and valuations.
