# Synthetic credit market screen

The screen compares whether an eight-applicant cohort can finance the same
productive durable, which offers borrowers and savers accept, and how payments
and access affect consumption shortfalls. Each case starts a fresh one-time
origination queue followed by 60 quarterly periods of servicing. Loans advance
4,800 settlement ticks for a durable costing 4,800 in period zero, when the
consumption basket price is one. All inputs are synthetic. Use the following
focused tests from the repository root.

```sh
python -B -m unittest studies.grid.test_credit -v
```

`cases()` supplies the paired cases and `run(**case)` returns a flat row.
There are 39 institution–contract configurations, four realized scenarios,
three standards and two pricing rules. The competitive configuration exposes
the combined institution-specific menus to each household.

## Shared paths and choices

Each applicant has a fixed position in the origination queue, an observable
wage, cash above the transaction reserve and a separately pledgeable security.
The same price-index arithmetic applies across standards. Prices increase by
0.5% quarterly under fiat and decrease by 0.5% under both mature Bitcoin and its
conventional fixed-stock twin. These prescribed paths approximate positive and
negative 2% annual inflation. The two fixed-stock labels share every
economic rule here. The benchmark excludes endogenous CPI, an issuer balance
sheet, fiat stabilisation and Bitcoin-specific operating costs. It identifies
only the effects of the stipulated price paths conditional on this setup.

Normal income follows the opening wage. Temporary loss cuts the wage to 52%
in quarters 6–12, rebounds to 118% in quarters 13–17, then returns to normal.
Permanent loss cuts the wage to 69% from quarter 6. Realized drought uses
normal incomes with lower funding capacity visible at origination. Quotation
uses a common fixed 70/20/10 probability mix of normal, temporary and
permanent paths, each evaluated for the specific applicant. No realized wage
shock enters origination or applicant sorting.

A financed durable supplies one quarter of equipment access in each remaining
period, independently of the financing close. It generates 205 real ticks of
net operating cash per quarter in normal times, falling to 45 on temporary
loss and 95 on permanent loss, with a rebound to 245. The secured contract
pledges separate securities. Seizing them leaves the productive durable in use.
Service counts reflect access under these durability and continuity assumptions.
Unfunded applicants have neither the durable nor its earnings. Borrowers can
self-finance if initial cash covers the cost, with a 120-real-tick liquidity
charge in their choice score. This cash is reserved for the capital purchase
decision. The servicing experiment treats payment capacity as a quarterly
flow above protected spending, excluding precautionary cash drawdowns.

Borrowers compare expected real net project income, paid cash and foregone
collateral, an imputed service value of 96, 114 or 132 real ticks per
quarter, half of the reduction in measured needs shortfalls, and a 400-tick
charge for default against the same score if self-funded or unfinanced. DeFi
borrowers also incur collateral lockup disutility equal to the posted value
times the expected closing quarter divided by 240. Among
finance offers passing both parties' tests and the settlement limits, each
borrower chooses the highest score. Ties favour higher lender surplus, then
a fixed ordering of channel, design and price. Credit is assigned sequentially
without congestion or strategic pricing. The disclosed applicant-specific
evaluation allows selection by observable income and security. It supplies
no estimate of adverse selection on private information or a Nash equilibrium.

## Debt, project cash flow and claim losses

The common schedule uses the existing loan ledger. The fixed loan amortizes
over 40 quarters or 60 for the longer control. The cap is 27% or 8% of
verified income, and expires at 40 or 60 quarters according to the extension
right. For the baseline 27% cap, the largest scheduled capped instalment is
280 nominal ticks and the smallest protected nominal spending is 999 ticks.
A wage large enough to make the cap tighter than free cash therefore also
makes the cap larger than the current scheduled instalment. The baseline
cap can still affect arrears, default and catch-up. The 8% sensitivity can
directly reduce current paid instalments in the same cohort.
The income share allocates a share of current nominal income based on
the level payment and reference income, and expires at 60 quarters. The
purchasing-power index loan keeps the ledger in basket ticks and converts
payments at the prior quarter's released price. The declining contract's
scheduled nominal instalment falls 2% effective per year. Its opening
instalment equates the discounted declining schedule to the principal at
the quoted coupon. The maturity payment calls the remaining balance,
including any rounding residual or arrears. Coupons are APRs divided by
four, applied to settlement ticks or to basket ticks for indexed debt.
Dated balances and transfers use integer
ticks, with exact fraction arithmetic for conversion, comparison and interest
carry. The study uses the pilot rule of default at arrears equal to three
base instalments. For the declining schedule this threshold follows the
current scheduled instalment. Protected spending is 1,350 real ticks per period and the
separate needs target is 1,760. The resulting unmet spending and hardship
quarters include all eight households. Converting nominal outflows back to
real consumption cannot spend a rounding tick of the protected tier. The
unfinanced consumption comparator removes the durable from all households,
including those capable of self-financing.

Quarterly instalments are rounded to ledger ticks. Fixed debt calls the
remaining principal at maturity. Capped debt retains the rounded scheduled
instalment through expiry, subject to the cap. The 600-bps normal-income
fixture for applicant 1 leaves 24 unpaid ticks at the 40-quarter capped
expiry with zero permitted deferral. The extension pays off in quarter 41.
The expiry count can therefore include an instalment-rounding residual.
Compare it with capped deferrals and nominal charge-offs before attributing
the result to hardship relief.

Debt expires or charges off under the pilot, with zero recovery except for
DeFi. A DeFi applicant must pledge a security worth at least 115% of the
advance. On default or expiry a funded buyer can buy sufficient units of the
pledged security at 85% of its initial nominal appraisal, limited to the
outstanding amount. Borrowers bear the loss of the transferred security,
and lenders receive the sale proceeds once. The screen prescribes buyer
liquidity and a fixed appraisal in settlement units. It excludes price feedback,
foreclosure on the financed durable, price-oracle failures and the option to
sell the collateral outright as a funding source.

Revenue-contract investors receive a fraction of gross project receipts, capped
at twice the original advance in total. Equity investors receive a share of
net operating cash and no terminal resale value. Both rights expire at the
60-quarter horizon, and payments cannot use protected funds. These designs have
no debt balances or debt default. Cash received below the advance is reported
as unrecovered principal across both debt and contingent contracts. That
measure compares cash receipts with original funding and differs from legal
debt balance or mark-to-market loan loss. Debt charge-offs after collateral
recovery are separately measured in settlement ticks. The purchasing-power
index contract uses the last published conversion for the charged-off balance.

## Funding, settlement and interpretation

The direct, pool, DeFi and contingent channels draw prefunded cash from their
respective capacity limits. Bank offers are funded by creating a deposit,
followed immediately by a full transfer to an outside merchant. The deposit
leaves the originator and drains its reserves, so its opening depositor
liabilities stay in place. Loans and servicing costs must fit the bank's
post-transfer 20% reserve and 10% risk-weighted capital requirements. Only
opening capacity is available while the cohort originates. The isolated bank
book starts with 28,000 reserves, 20,000 existing loans at par, 35,000 deposits
and 13,000 equity. The drought models a matched 12,000 reduction of opening
deposits and reserves. Net realized marginal collections after advances and
costs flow to bank equity, with deposit impairment after equity is exhausted.
The drought halves nonbank funding limits. The competitive menu shares one
settlement budget across all channels in addition to each channel's own limit.
This screen excludes post-origination runs, insurer funding, recovery delays,
price-impact sales and central bank lending.

The investor benchmark holds the advance plus the same up-front servicing
ticks in liquid settlement cash until quarter 60. Funding instead pays the
advance and incurs the origination cost, then retains any collected nominal
receipts as cash through quarter 60. The output reports both in terminal
real ticks. Expected willingness to fund deducts the institutional liquidity
charge applied to the advance up to expected closing and a fraction of
the expected downside against held cash. These charges influence selection
and represent disutility without inventing cash transfers. Bank participation
uses marginal asset cash flows against holding reserves, before applying any
losses to equity and deposits. The bank and the other institutions use the
same hold-versus-lend calculation with different disclosed costs and risk
preferences. All channel parameters are held constant across monetary labels.

The fixed-price screen offers 6% APR or a 55% contingent share. The grid
considers 0% to 20% APR across eight prices and 15% to 95% across nine
contingent shares. Both require willing savers and borrowers. The rows report
accepted coupon and contingent share sums separately. They distinguish
underwriting exclusions, borrower refusal, failure to find a quote with
willing investors, and exhausted capacity. Self-financing is a separate
outcome. The results describe a scenario-dependent comparison and include
access, lender costs, default losses and aggregate shortfalls. Parameter
values, financing need, timing, risk preferences and choice rules require
independent evidence before the ranking is used to interpret actual markets.
