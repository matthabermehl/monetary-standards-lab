# G02 stock-flow benchmark for deposit banks

Two banks settle a synthetic household mortgage and an interbank loan. The
independent stock-flow equations and the E03 bank ledger agree exactly on the
financial books and the refusal reason after each event. The experiment uses
the same opening stocks, dates, amounts, counterparties, lending floors and
discharge decision in both implementations.

Caiani et al. (2016), section 2 and appendix B, motivate the use of matched
financial instruments and transaction flows. Their model links deposit
creation and cross-bank reserve transfers to firm lending. Table 1 assigns no
opening loans to households. This benchmark uses a household mortgage and a
funded bank-to-bank facility to test bilateral exposures. The paper's
sectoral dynamics, central bank accommodation, calibration and simulated
moments are outside this experiment. [Caiani et al., *Journal of Economic Dynamics and Control*](https://doi.org/10.1016/j.jedc.2016.06.001)

## Common inputs and units

One tick is one nominal synthetic currency unit. The two banks start with 32
and 30 reserves. Those 62 ticks are paired with liabilities of a passive
issuer whose opening financial net worth is −62. Bank A has an older loan
of 80 and owes an existing saver 100 in deposits. Bank B owes the borrower
20 in deposits. The banks start with equity of 12 and 10, respectively.
Both banks require reserves of at least one fifth of deposits and equity
of at least one tenth of gross loans for new advances. There are no
allowances or account restrictions in this example.

The borrower already owns the pledged home. The seller delivers five units
of renovation service after receiving the mortgage-financed invoice of
10 ticks. One unit of that service is defined as one reference basket in
this synthetic example. The opening and first two quarters use 2 ticks per
basket. The third quarter uses 5/2 and the fourth uses 3. A nominal stock
divided by its current basket price measures purchasing power at that date.
The 80-tick final household credit stock is therefore 80/3 baskets. The
price path is imposed and has no effect on the contractual ticks.
Physical services and financial net worth are reported separately. The
financial books exclude the marked value of the house, the renovation,
and the pledged bank equipment.

All dates are ordered quarters and each event has a unique name in the
tape. The coupon, principal and discharge amounts are imposed in integer
ticks. The example applies no rate accrual, forecasts, underwriting model,
collateral valuation response, liquidation or recoveries. A zero-recovery
discharge is a legal reduction of both loan asset and debt. The alternative
repayment uses funds already held at Bank B. Both paths retain the existing
saver and the seller.

## Financial identities

For each bank, reserves plus gross loans equal deposits plus other debt
plus equity. The issuer's liabilities equal both reserve balances summed.
At settlement, the originator creates both the mortgage and the deposit.
The invoice shifts the household deposit to the seller and shifts reserves
in the same direction. A funded interbank draw moves reserves from lender
to borrower and creates a loan and matching debt. The loan limit is
4, based on an 8-tick collateral value and a one-half haircut. Interbank
principal retires that pair. Interbank interest moves reserves and equity
from borrower to lender by the same amount. It leaves total bank equity
unchanged.

A mortgage payment from a different bank moves reserves equal to principal
plus interest. It reduces the borrower's deposit by that amount and the
loan face by principal only. Bank A earns the coupon. On discharge, both
sides of the loan principal extinguish, Bank A loses equity, and reserves
and deposits remain at their pre-event levels. Financial stocks and
settlement use exact integers. The deflator and the capacity tests use
exact fractions.

[The independent model](model.py) advances named stocks from these
equations and checks each bank's financial identity and the reserve sum
after every event. [The E03 adapter](adapter.py) submits signed operations
to the production bank, reconciles the paired claims and checks the
journal boundary at each event, including refused credit. It compares
admission and financial books including reserve issuer, households,
bank-level stocks and collateral liens. The five physical renovation
units and their invoice price are checked in the independent model only.
[E03 bank institution](../../../lab/bank/README.md)

## Results

The default case produces these quarter-end books. New credit refers
to household principal originated during that quarter. The outstanding
interbank loan is a separate stock.

| Quarter | Bank A reserves | Bank B reserves | Bank A equity | Bank B equity | New household credit | Household credit outstanding | Interbank principal outstanding |
|---|---:|---:|---:|---:|---:|---:|---:|
| Opening | 32 | 30 | 12 | 10 | 0 | 80 | 0 |
| 1 | 22 | 40 | 12 | 10 | 10 | 90 | 0 |
| 2 | 31 | 31 | 14 | 10 | 0 | 87 | 4 |
| 3 | 31 | 31 | 7 | 10 | 0 | 80 | 4 |
| 4 | 26 | 36 | 6 | 11 | 0 | 80 | 0 |

- **Settlement changes credit availability.** After the invoice, a second
  three-tick advance paid directly to the seller would put Bank A reserves
  at 19 against 100 in deposits. The proposal fails the reserve floor.
  Crediting the borrower at Bank A instead leaves 22 reserves against
  103 deposits and the advance clears.
- **The same credit decline has different loss bearers.** Quarter three
  discharges or repays the same seven ticks of mortgage principal. Both
  paths finish with 80 ticks of household credit. With discharge, Bank A
  finishes with equity of 6 and Bank B holds 25 in customer deposits. With
  repayment, the corresponding stocks are 13 and 18.
- The comparison detects a corrupted quarter-one deposit credited to the
  wrong household even though bank totals and the terminal state still
  agree. Tests also detect a missing or duplicate event and an inconsistent
  invoice quantity.

## Reproduce on CPU

From the repository root with Python 3.11 or later, using the standard library.

```sh
python3 -B -m benchmarks.independent.stockflow --compare
python3 -B -m benchmarks.independent.stockflow --case repay --compare
python3 -B -m benchmarks.independent.stockflow --case internal --compare
python3 -B -m unittest benchmarks.independent.stockflow.test_stockflow -v
python3 -B tools/plan.py verify E03
```

The benchmark prints the opening row and nine event rows as JSON lines.
Omitting `--compare` runs the equations independently of the production
engine. Each comparison reports its matched row count. Real values are
printed as exact fractions in strings.

This is the credit-accounting part of G02. The matched fixture runs the
banking institution in isolation. The full G02 gate also requires small
common innovations at a coupled fiat steady state, with impact and
four-quarter responses under sticky and perfectly flexible prices. This
accounting tape has no steady-state allocation, price-setting equation
or endogenous default probability, and supplies no macroeconomic or
empirical validation. [G02 companion HANK benchmark](../README.md)
