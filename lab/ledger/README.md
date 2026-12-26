# Atomic financial ledger

Run the synthetic acceptance cases from the repository root.

```sh
python3.12 -B tools/plan.py verify B03
```

The institutional case starts with 100 base ticks at one tick per whole unit.
The owners hold 40 direct, 20 in channels, 20 and 10 in two banks' reserves,
and 10 in the treasury. Moving five into a channel leaves 35 direct and 25 in
channels. A 12-tick loan at the customer's bank creates a matched loan and a
matched deposit. Eight of those deposits clear across banks using reserves,
leaving 12 and 18 in bank reserves and four and eight in customer deposits.
The base remains 100.

## Use

Construct a `Ledger` for one branch with B01 actors, zero-balance accounts,
an opening stamp, and any titles and claim pairs. Provide nonzero opening base
allocations by account ID. The opening journal records endowments, with a
counterparty liability when the base has an issuer. A base currency uses one
settlement issuer or outside-asset status across its accounts. An optional
`Issuance` row authorizes one increment at an exact stamp, actor and base
account. A currency with no scheduled rule has fixed base stock.

Use account instruments `cash`, `reserve`, `channel`, `backing`,
`inaccessible`, `deposit`, `custody`, `loan` and `liability`. A `Claim`
links one asset to its exact liability account with matching currency and
seniority. The liability account belongs to the issuer or obligor and names
that same actor as its issuer. Each custody claim names its own segregated
backing account. The ledger creates equity accounts. Each bank has at most
one reserve account per currency and only bank actors issue deposit claims.

- `transfer` clears a named payment and optional funded fee. A bank transfer
  settles the change in reserve holdings together with both deposit books.
- `reserve` locks a B01 reservation against a payment ID. Its amount covers
  the principal and any settlement fee. `settle` consumes the hold and, if
  requested, exchanges the seller's title for the cleared payment. Validation
  failure leaves the entire pre-state available for a corrected attempt or
  cancellation. Use `cancel` with a reason such as `delivery_failed` to
  release the hold without postings or title change. Expired holds require
  explicit cancellation before a B01 snapshot at or after expiry. The global
  actor can cancel an expired hold.
- `custody` moves cash into the segregated backing account against a matched
  custodial claim. Redemption reverses the cash and claim movements.
- `originate` creates a loan and either uses named available funding or
  books a deposit at the lender's own bank. Its claim ID is also its unique
  origination payment ID. A named collateral asset must belong to the
  borrower and can secure only one outstanding loan. `repay` clears
  principal with funded payment or extinguishes a deposit at the loan bank.
  Full repayment releases the lien.
- Read the immutable journal, account and reservation views, title records,
  stock, and per-actor balance sheet. `reconcile` compares paired claim
  balances and segregated backing and checks the entire base stock against
  opening plus authorized issuance. Journal debit and credit totals match
  by actor and currency at each committed stamp.

Commands use distinct event IDs and strictly advancing stamps. Cash and
claims use exact integer currency ticks. Equity here is the residual of this
financial chart. Titles carry no book valuation, and the cash side of a
purchase records each actor's financial gain or loss. Capital and reserve
ratios, impairment, accrual, contractual interest, and credit underwriting
belong to later stages. This reference ledger clears individual transfers
in memory. The caller owns cross-run durability, expiry scheduling and phase
ordering.
