# Deposit bank and settlement

Run the synthetic accounting checks from the repository root with Python 3.11
or later and the standard library.

```sh
python3 -B tools/plan.py verify E03
```

The example uses exact settlement ticks at one tick per currency unit.
Bank 1 opens with 30 reserves, 80 gross loans, 100 deposits and 10 equity.
A 10-tick loan adds 10 to both loans and deposits. Paying a customer of bank 2
reduces bank 1 reserves to 20 and its deposits to 100, while bank 2 gains
10 reserves and 10 deposit liabilities. A subsequent external advance of
one more tick fails the 20% reserve floor. In a separate branch, the borrower
repays the newly created 10 from their own bank deposit. This reverses both
claims and leaves reserves unchanged. Discharging 15 of an older loan then
reduces equity to −5 while preserving the other customer's 100 deposit.

## Settlement and credit

- `BankLedger` uses B01 actors, accounts, amounts, assets, and dated events,
  along with B03 claim pairs and debit/credit postings. Provide a named reserve
  account per bank and paired issuer-specific deposit and loan accounts. All
  accounts use one unit. The opening journal records provided assets and
  obligations with balancing financial equity. The larger restriction on a claim and its matching issuer liability
  limits the spendable balance. A tick held on both sides counts once.
  Use `spendable_ticks(account_id, when)` for dated payment capacity.
  An unavailable side contributes zero capacity. Actual payment instructions
  still require both sides to be available. One shared base issuer is required for issued money. The
  fixed-stock case uses outside base assets.
- `originate` can credit the borrower's deposit or pay a named destination in
  the same event. Check the post-event floors at the originating bank, using
  unit risk weights on net loans and liquid reserves against demand deposits.
  The fixture uses 10% capital and 20% reserves. Model a promised external
  disbursement with the destination on the origination event so the test
  includes its reserve drain. Existing deposits can withdraw against the
  available settlement balance even below the prudential floor.
- `transfer` settles an owner-authorized gross payment. A clearing event
  with actor 0 accepts signed payment intents using stable payment IDs.
  Clear same-bank transfers first. For the external stage, require gross
  customer funding before the stage, then settle the reserve vector together
  if it fits. Otherwise settle in ascending priority and payment ID,
  paying up to available deposit and reserve limits. Record every paid and
  unpaid amount with its original named creditor and reason. To retry an
  unpaid amount, submit a new payment ID for the residual. The caller records
  any freeze or failure decision and decides when to open the next wave.
- `repay` reduces principal in matched books and records paid interest as
  bank income. `set_allowance` deducts a contra-asset from equity.
  `charge_off` books a discharge and consumes available allowance.
  `apply_workout` takes a D02 claim movement, matched by the configured
  integer-to-ledger claim ID mapping. Recovery requires a clearing event
  naming the authorized payment source in its subject ID and actual available
  funds. The clearing coordinator supplies this event only after verifying
  estate or account-holder authority. Title, occupancy and auction validity
  remain with the D02 caller.
- `open_line` registers lender-approved terms against collateral titled to
  the bank borrower and checks its haircut and exclusive pledge. A named
  funding account must fund each draw. Several facilities can compete for
  that cash, and the ledger reports a shortfall if it is unavailable. A
  funded bank lender must satisfy its post-draw floors. A facility with no
  funding account can open only for the configured central issuer.
  `draw_line` then creates matched reserve assets and issuer liabilities,
  alongside the facility loan and bank debt. `repay_line` retires those
  reserve liabilities and the repaid principal. Any paid coupon separately
  increases issuer equity. A zero-balance facility can close and release
  its collateral. The caller supplies dated valuation, terms, consent and
  any coupon due.

The module is a serial accounting reference. The caller supplies the B04
phase clock and authenticated commands. Journal postings aggregate each
event's net accounting movements and preserve requested and paid legs for
clearing waves. `reconcile` checks paired balances, segregated backing,
financial books, and total settlement stock. The caller owns custody
operations, market title transfer, funding commitments, freeze and resolution
policy, reserve remuneration, and durable checkpoints. Static charts
require claim accounts to be named up front.
