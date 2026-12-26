# Fixed-price cohort replay

This synthetic study follows three eligible household needs for 60 quarters under four loan schedules. Each arm starts with the same balances, work opportunities, collateral bids and rental vacancies. Approval is two of three in all four arms. The replay counts 240 person-quarters, including every denied household-quarter and every quarter after repayment, default or displacement.

From the repository root with Python 3.11 or later, run the acceptance check and print the results.

```sh
python3 -B tools/plan.py verify D05
python3 -B -m studies.cohort
```

| Schedule | Base and final quarters | Mean essential shortfall | Collection ticks | Recovery ticks | Pool cost ticks | Unsold face ticks | Net baskets vs. custody | Net baskets at 1% quarterly discount |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Level | 40, 40 | 31/96 | 9,000 | 96,000 | 1,980 | 0 | −24.245 | −3.1224 |
| Cap | 40, 60 | 9/40 | 177,760 | 0 | 3,060 | 22,240 | −6.325 | +4.5497 |
| Extension only | 60, 60 | 37/120 | 100,000 | 48,000 | 2,540 | 0 | −13.635 | +1.9757 |
| Income share | 40, 40 | 9/40 | 132,000 | 0 | 2,820 | 68,000 | −17.705 | −1.9756 |
| Cap with shorter expiry | 40, 40 | 9/40 | 126,440 | 0 | 2,820 | 73,560 | −19.095 | −3.2889 |
| Share with rebound removed | 40, 40 | 9/40 | 123,000 | 0 | 2,820 | 77,000 | −19.955 | −3.9630 |

The cap with the longer expiry pays off home 1 in quarter 44. Holding the earnings path fixed and expiring it in quarter 40 leaves 8,120 ticks outstanding on home 1 and raises home 2's unsold face from 22,240 to 65,440 ticks. Removing only the rebound makes home 1's income-share loan end with 9,000 unpaid ticks. In this fixture, zero verified income makes the amount due on cap and share loans zero. Under the stated missed-payment rule, home 2 then retains housing through the unemployment spell. The level loan triggers a quarter-6 sale for both homes. The 60-quarter level loan triggers the same sale for home 2 alone.

The cap returns 179,700 ticks against the custody return of 205,000 ticks. That gap is 6.325 baskets at unit real weights. With a 1% quarterly discount, earlier fund distributions receive more weight than the single quarter-60 custody redemption and the discounted difference is +4.5497 baskets. The 22,240-tick open claim has zero terminal proceeds in both valuations.

## Opportunity tape and clearing

- The unit is a synthetic settlement unit with 100 indivisible ticks. A reference basket costs 4,000 ticks throughout and protects that amount of cleared cash before servicing. The basket weights housing and food equally. Housing is one service unit with a 1,000-tick reference price. Food is 30 units at 100 ticks per unit. Incumbent owners have zero current cash housing charge. Households retain unspent cash. The paid wage is 100 ticks per hour during employment. Zero employment gives zero earnings and undefined reference hours.
- Home 1 has one person, earns 5,500 in quarters 1–8, 14,500 in quarters 9–16 and 10,000 thereafter. The no-rebound comparison makes quarters 9–16 pay 10,000. Home 2 has two people and earns zero in quarters 1–24 and 8,000 thereafter. Home 3 has one person and earns 10,000 throughout. All earnings settle from the same prefunded payroll account. Everybody starts with zero household cash.
- All three households request 100,000 ticks at quarter zero. In stable need-ID order, the pre-funded 205,000-tick pool commits and settles the first two loans to households, which immediately pay the named home seller. Both need a loan to buy a house. The third request fails the pool cash limit and the household keeps its need and rental search through the horizon. The outlying region has no rentals on the tape. The same quarter-zero information fixes a zero coupon and 10,000 reference earnings. The cap protects the borrower from required payments above 27% of current earnings. Income share scales the base instalment by the current-to-reference earnings ratio. The posted commitment is valid for quarter zero. Investor willingness is supplied as a fixture input. Origination and liquidity are closed after quarter zero.
- Fund costs are 1,000 at setup, 15 each quarter and 10 for each live servicing event. Cap and share additionally pay 40 ticks for income verification for each eligible need at origination, including the denied need. The quarter-zero reserve covers setup plus 60 quarters of fixed and servicing costs at the full three-loan count and verification for all three needs. With that bound, funded draws and variable distributions leave enough cash for subsequent invoices. At quarter 60 the fund settles binding costs and returns remaining cash. Custody holds the same quarter-zero contribution for the same term without fees.
- D02 opens a nonrecourse estate after four straight quarters with unpaid amounts, or at expiry with outstanding face. Interest stops at entry. An auction first becomes eligible two quarters after entry. The bid tape is 35,000 ticks through quarter 5, 50,000 through quarter 8 and 30,000 afterwards. Each asset has its own funded buyer and a 40,000-tick sale reserve. A qualifying sale costs 2,000 ticks, paid from proceeds. The buyer settles recovery directly to the fund and any surplus to the household. A sale transfers title and starts the D04 rental process. One town slot is available in quarter 12 and one in quarter 25, at a 1,000-tick quarterly rent, 500-tick moving cost and one-quarter move delay. Unsold estates retain original housing. Open faces are reported at quarter 60 separately from cash proceeds and realized sale losses.

## Inspect the paths

```python
from studies.cohort import replay, replay_all

arms = replay_all()
cap_40 = replay("cap", cap_extension=False)
cap_40_no_rebound = replay("cap", rebound=False, cap_extension=False)
level = arms["level"]
home_two_at_sale = next(row for row in level.households
                       if row.outcome.quarter == 6 and row.approval.household_id == 2)
assert home_two_at_sale.auction.movements[0].paid_ticks == 48_000
assert level.valuation.discounted == level.valuation.discounted_reconciled
```

Join the household budget, D01 servicing payment and D02 estate by need ID through `households` and `approvals`. The `opportunities`, `rentals` and `collateral_bid_ticks` fields hold the exogenous inputs. `journal` and `custody_journal` identify dated transfers and named cash accounts. `fund_quarters` records opening cash, contributions, advances, collections, recoveries, costs, distributions and closing cash. The verifier replays every cash leg from the same opening stock. The acceptance test also settles the level journal through the B03 ledger. D03's dates and actual distributions supply one valuation. A second recovers investor distributions independently from retained cash changes and settled operating flows. The two methods agree exactly with unit weights and with the stated quarterly discount.

The separate `credit_fixture()` replay checks all four single-loan cases in [Credit](../../docs/CREDIT.md) through D01. Its loan uses a 25% cap, downturn in quarters 9–16, rebound in quarters 17–24 and no liquid carry across quarters. It writes off the remaining balance at three instalments' worth of arrears or expiry, with zero recovery. For example, the level loan collects 32,000 ticks and writes off 68,000 in quarter 16. The cohort instead uses the 27% cap, earlier shock, explicit household cash carry, D02's consecutive missed-payment rule and funded auction. These changes explain differences in timing and recoveries between the two examples. Both replays use invented costs or prices and hold the price path and other opportunity inputs fixed within each comparison. The displayed outcomes are exploratory contract and funding mechanics.
