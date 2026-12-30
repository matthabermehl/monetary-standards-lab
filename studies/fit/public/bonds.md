# Quarterly federal financing

This ledger finances the public investment experiment in CAD. One federal issuer
collects assigned general-government revenue and pays for the modeled public
services and investment, including federal grants for provincial delivery. This
is a consolidation assumption for the experiment. It does not represent separate
provincial budgets, provincial market debt, or provincial notes sold to the Bank
of Canada. Foreign investors hold and use assigned CAD deposits. A purchase
does not convert foreign currency or add an outside source of funds.

## Cash and claims

All cash, principal and paid coupons use integer nominal ticks. The caller
settles taxes and supplies the corresponding revenue and investors' **unlocked**
CAD deposit balances after collection. The ledger returns separate deposit changes
from securities transactions for the two investor groups. The caller posts the
spending payments and can track them separately from bond purchases and service.

1. The quarter begins with carried Treasury cash, collected revenue and remittance
   of a specified fraction of previously retained central-bank coupon income.
2. The federal issuer offers a par bond at one annual nominal coupon for a fixed
   term. Domestic and foreign investors can decline, bid an amount, or set a
   minimum yield. Their accepted bids cannot exceed unlocked deposits. The
   intended issue covers only the cash gap for current debt service plus requested
   spending. If more market demand is available than required at the offered
   coupon, the auction allocates the available amount pro rata by eligible bids.
3. The Bank of Canada can take a predetermined share of **actual** issuance,
   subject to an independently specified quarterly tick ceiling. When market
   bids are too small the total issue falls. At zero market bids there is no
   primary issuance. New issues do not earn coupons in the issue quarter.
4. The Treasury settles interest and principal due. Bonds pay the annual coupon
   divided by four, with fractional ticks carried by cohort through maturity.
   Any fractional tick below the settlement unit after the final coupon expires.
   Maturing principal is retired and refinancing creates new dated claims.
   Same-quarter principal and coupons flow to their recipients after the
   auction. An investor can roll over with opening unlocked deposits, but
   receipts from the rollover itself cannot fund its auction bid.
5. Mandatory spending, if specified, is part of total requested spending and is
   funded before any other spending. Failure to cover required debt service or
   mandatory spending raises a funding error without a partial update. The
   ledger reduces other spending to the funded amount and carries unused cash
   to the next quarter. Unfunded requests create no cash or debt. The reported
   financed deficit is spending plus interest less revenue and remittance, with
   surpluses reported as zero deficit. It excludes maturing principal and may
   draw on old cash as well as new issuance.

For an endogenous demand assumption, `market_bid` reserves at most a specified
fraction of liquid deposits. Its bid increases linearly with the spread between
the offered coupon and the greater of the alternative nominal return and expected
inflation plus a real-return hurdle. The rate outlook must be available before
the auction. Investors decline at or below that hurdle. The participation
ceiling and ramp width must be set as scenario parameters or fitted using
admissible data. For context the federal debt management report attributes 30.5%
of outstanding Government of Canada marketable securities in 2018–19 to
non-residents. Ownership shares are stocks and do not specify how much investors
bid today. [Department of Finance debt management report, 2019–20](https://www.canada.ca/en/department-finance/services/publications/debt-management-report/2019-2020.html)

The integrated scenario offers five-year par debt. Its annual coupon is the largest of 3%, the annual policy rate plus 1.25 percentage points, and expected inflation plus 1.25 points. The domestic household group bids from liquid balances after the levy on its prior dividends. The foreign bidder uses the carried trade deposit. Each can bid up to 20% of eligible funds. The hurdle uses a 0.5 point real premium over expected inflation and the outside rate as a lower bound. Participation rises to its ceiling over the next two points. Foreign investors use 2% inflation and a 2% outside rate. These are scenario choices. The domestic coupon rule deliberately offers a positive spread. It does not recover a historical yield curve.

The Bank can take at most 10% of requested public spending in ticks and the dated fraction below of actual issuance. Opening modeled principal is zero. The simulation tracks incremental borrowing only. The historical general-government debt stock has different coverage and maturities. The reserve counterpart is posted through the commercial bank, with a segregated treasury deposit inside the model deposit book.

## Routine primary purchases

From 1996 the Bank of Canada adjusted its holdings of federal bills and bonds
to better reflect the composition of federal debt, publishing the intended
minimum on each tender. A 2004 change reduced the Bank's participation in
10- and 30-year issues and increased its participation in bill auctions.
The model uses a scenario cap of 10% through 2009Q2 as a placeholder in the
absence of a maturity-weighted early series. The official sources establish
purchase activity in that period without supporting a uniform 10% figure.
[Bank of Canada, September 2004](https://www.bankofcanada.ca/2004/09/changes-minimum-bank-canada-bond-purchases/)

| Quarter assigned | Scenario cap | Official notice |
| --- | ---: | --- |
| 2009Q3 | 5% | [July 2009](https://www.bankofcanada.ca/2009/07/changes-minimum-nominal-bond-purchases/) |
| 2010Q4 | 15% | [October 2010](https://www.bankofcanada.ca/2010/10/change-in-minimum-bank-canada-nominal/) |
| 2011Q4 | 20% | [October 2011](https://www.bankofcanada.ca/2011/10/change-minimum-nominal-bond-purchases/) |
| 2015Q4 | 15% | [September 2015](https://www.bankofcanada.ca/2015/09/changes-bank-canada-framework/) |
| 2017Q1 | 14% | [February 2017](https://www.bankofcanada.ca/2017/02/bank-canada-announces-reduction-minimum-amount-government/) |
| 2017Q4 through 2019Q3 | 13% | [December 2017](https://www.bankofcanada.ca/2017/12/bank-canada-announces-reduction-minimum-amount/) · [August 2019](https://www.bankofcanada.ca/2019/08/expansion-of-term-repo-operations-for-balance-sheet-management-purposes/) |

Each quarter uses the announced level at its end. These historical percentages
describe intended minimum allocations for nominal federal bonds. Their use as a
maximum modeled allowance, together with the separate tick ceiling, is a scenario
assumption. The implementation excludes bills, the maturity mix, security-price
and reserve-interest risk, and the central bank balance sheet outside its modeled
federal bonds and related flows. Run the control with `primary_bps=0` or
`primary_limit=0`. This prevents new primary purchases while honoring existing
obligations. Those controls default to zero. The 2020 extraordinary federal
and provincial programs used secondary purchases after securities issuance.
The ledger has no such intervention. [Federal program](https://www.bankofcanada.ca/markets/market-operations-liquidity-provision/market-operations-programs-and-facilities/government-canada-bond-purchase-program/) · [Provincial program](https://www.bankofcanada.ca/2020/04/bank-canada-introduce-provincial-bond-purchase-program/)

## Settlement identity

The model keeps Treasury cash inside the aggregate commercial-bank deposit
boundary. An official primary purchase credits the historical federal cash
account at the Bank of Canada. The experiment aggregates that account into
commercial-bank deposits and recognizes the associated reserves and deposit at
purchase rather than when funds leave the official government account. It has
no intraday reserve layer or separate Receiver General account. Under this
convention primary purchases create matching Treasury deposit and commercial
bank reserve ticks. Payments out of Treasury deposit transfer those ticks to
the recipient. Central bond principal redemption reverses the corresponding
reserve and deposit creation. A coupon paid to the Bank of Canada reduces
Treasury deposits and reserves and increases modeled central-bank equity.
The next quarter remits up to that prior retained income, increasing Treasury
deposits and reserves by the same amount and decreasing modeled equity.
`remittance_bps=10000` makes this a one-quarter lag for all income. The historical
Bank remitted surplus to the Receiver General, with adjustments under its
remittance agreement. The lag and restriction to coupon income are modeling
choices. [Bank of Canada Annual Report 2019, financial results and note 17](https://www.bankofcanada.ca/ar-2019-en/)

For each successful quarter:

```text
Δ Treasury deposit + Δ domestic investor deposit + Δ foreign investor deposit
  + spending − collected revenue
    = Δ reserves
    = Bank of Canada acquisition − redemption − coupon + remittance

Δ Bank of Canada bond assets = Δ reserves + Δ modeled central-bank equity
Δ federal debt principal = federal issue − federal maturity
```

The integration owns the opening reserve stock and must apply the signed change
to that stock. The bond ledger's modeled central-bank equity is carried and
remittances debit it, so unchanged assets and reserve increases from remittance
have a corresponding reduction in equity. Coupon payments and principal
redemptions to private investors are already included in their deposit changes.

Run the ledger checks from the repository root.

```sh
python -B -m unittest studies.fit.public.test_bonds -v
```
