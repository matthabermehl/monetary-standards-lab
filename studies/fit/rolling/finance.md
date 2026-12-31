# Federal and provincial financing in the Canadian replay

Federal bonds disappeared in every PR #19 reference history in 2007 Q1. The revised Canadian accounts record C$279.18 billion of book bonds at the same date. The model calculates opening coupons from interest on all liabilities and applies them to only one class of bonds. It also issues bonds to cover immediate funding needs. We tested the two choices separately.

## Financing from 1997 Q2 through 2007 Q1

Flow figures are percentages of cumulative nominal GDP over the period. Closing debt and deposits use annualized nominal GDP. Estimates are means of 16 fixed-operation uniform paths. All 16 downturn paths give similar magnitudes.

| Case | Primary surplus | Gross interest | Gross new bond issues | Closing bonds | Closing cash or deposits |
|---|---:|---:|---:|---:|---:|
| Canada | 4.04 | 3.21 | 3.73 | 18.04 | 0.27 |
| PR #19 | 4.09 | 0.80 | 1.49 | 0.00 | 3.61 |
| Higher interest coverage | 4.09 | 1.42 | 2.21 | 1.72 | 0.20 |
| Separate maturity schedules | 4.09 | 0.89 | 0.83 | 2.01 | 4.83 |
| Financial asset purchases | 4.09 | 0.96 | 2.78 | 6.93 | 0.00 |
| Gross issuance goal | 4.09 | 1.06 | 3.99 | 18.26 | 19.80 |
| Joint change | 4.09 | 2.06 | 4.33 | 25.83 | 9.79 |

Canadian primary surplus here is accrual net lending plus gross interest. The model uses cash revenue less settled operating payments, before interest, central-bank remittances and asset purchases. The fit in one column is insufficient to validate the budget. The higher interest control keeps a small federal balance and still falls short of observed interest. The gross issuance goal alone nearly matches the bond stock at 2007 Q1 while accumulating excessive treasury cash. The joint change overshoots the 2007 Q1 federal book stock and ends 2019 Q3 with provincial and regional debt around 45% of GDP versus 33.87% for the narrower observed provincial and territorial series. The published [aggregates](finance-report.json) include shortfalls and the different government perimeters.

The Canadian stock of federal bonds fell by 0.455% of cumulative GDP across this accounting window. Archived issuers redeemed the equivalent of 4.165% of GDP and issued 3.730%. Federal net purchases of financial assets were 0.830% of GDP and the financial account recorded nearly flat net liabilities across instruments, +0.011% of GDP. Transactions and stock changes have their own columns, as do the discrepancies between the capital and financial accounts. Using book stock changes as cash flows would mix transactions with other changes in the accounts. Issuance and retirements use par-value direct and guaranteed securities. Stocks and financial transactions cover the national accounts issuer and instrument perimeter.

## What the study changes

- **Interest coverage** applies the historical opening ratio of total liabilities to bond face to the inherited coupon proxy. This tests the effect of the missing interest bill with the original face values and holders. The rates are cash-service proxies. A later structural model should represent bills, other liabilities and their respective holders explicitly.
- **Maturity** estimates the inverse turnover of archived gross retirements relative to opening national accounts bond stock. It uses quarterly observations through 2013 Q4 and rounds to **27 quarters federally and 42 provincially**. Replace the common five-year ladder with issuer-specific opening ladders and new issue terms. The [OECD study](https://www.oecd.org/content/dam/oecd/en/publications/reports/2010/08/a-simulation-model-of-federal-provincial-and-territorial-government-accounts-for-the-analysis-of-fiscal-consolidation-strategies-in-canada_g17a1ec6/5km7pf8xkvxs-en.pdf) estimates different long-run refinancing shares for different issuers against a broader market-debt perimeter. Short-term instruments and cross-issuer reconciliation need further work before interpreting our effective terms as a maturity distribution.
- **Financial assets** fund a quarterly purchase goal using the mean training ratio of net acquisition of nondeposit financial assets to GDP. Payments for these assets come after operating and fixed capital budgets. The goal was 1.07% of preceding-quarter GDP for the federal issuer and 1.28% for the provincial issuer. Through 2007 Q1 in the assets-only uniform arm, actual payments were 1.062% and 0.337% of cumulative GDP. The joint arm paid 1.062% federally and 0.060% provincially over the same period. Asset prices, return income and subsequent sales stay outside this fixed-operation comparison.
- **Gross issuance** requests a share of the preceding quarter's output, based on the training average of gross issues relative to GDP. The [Finance Canada debt strategy](https://www.budget.canada.ca/2007/plan/bpa3-eng.html) illustrates why gross borrowing and even net *cash* financing need may persist during an accrual surplus. The goal is a sensitivity. Unwilling or unfunded bids remain shortfalls. Unused proceeds belong to the issuer. Closing liquidity and portfolio composition matter alongside gross volume. This stress shows why liquidity management needs explicit desired cash and maturity commitments.

Each arm replays the PR #19 operating requests, the reference payment amounts as ceilings, and the same market bid envelopes. Actual payments can be rationed when debt service leaves insufficient funds. In the joint uniform arm, the provincial and regional authority paid 0.425% of cumulative GDP less than the reference through 2007 Q1. The federal reduction over that interval was zero. In 2015 Q1–2019 Q3, the cuts were 0.161% federally and 0.162% provincially, each relative to the original settled payments. Downturn estimates were 0.427%, zero, 0.167% and 0.161% for those same authority and window pairs. The primary balance shown in the table reflects actual replay payments. The auction uses the preceding nominal model GDP to scale new policy requests. Maturing holders can exchange claims under the reference assumptions. The existing bond code pays actual interest, redemptions and mandatory grants from fiscal receipts, carried cash and finite bids. The two issuers share demand-weighted bid reservations. The provincial budget cannot fund the federal grant to itself. The experiment does not replenish a private buyer through a balancing entry. Changed government payments do not feed back into output, household liquidity or deposit-funded bids in this study. These are conditional funding sensitivities and they cannot identify a market-wide causal effect.

## Separate pension accounts

Statistics Canada publishes CPP and QPP contributions, investment income, pension transfers and operating expenditure separately. In 2015 Q1–2019 Q3 the CPP's contributions and investment income were 2.350% and 0.418% of GDP against benefits of 2.028% and other expenditure of 0.215%. The analogous QPP figures were 0.685%, 0.090%, 0.652% and 0.005%. Their calculated current balances were +0.525% and +0.118%, respectively. No plan revenue or pension benefit is assigned to a provincial treasury in this reconstruction. Federal old-age benefits remain a separate program. Following the [PBO's separate projection perimeters](https://www.pbo-dpb.ca/en/publications/RP-2425-014-S--fiscal-sustainability-report-2024--rapport-viabilite-financiere-2024), an endogenous simulation will need individual opening portfolios as well as individual contribution and benefit rules. The national balance sheet series used here publishes the combined social security funds. Combined net financial assets reach 13.35% of annualized GDP in 2019 Q3. The study leaves that combined stock unallocated and compares it to the separately reported pension flows. In every one of the 91 quarters, CPP plus QPP revenue less expenditure equals the pooled net financial investment. That figure also equals net financial asset acquisitions less net liability transactions. Gross asset purchases alone would omit changes in liabilities.

Federal, provincial and local revenue, expenditure, transfers and nonfinancial capital acquisition are visible individually in the historical output. Provincial and local flows cannot be added directly without consolidating transfers. They exclude the distinct CPP and QPP current accounts. Pension separation is a historical accounting result here. The conditional issuer replay keeps PR #19's operating payment ceilings, including its existing pension assumptions. Actual payments remain subject to available financing.

## Sources and reproduction

- [Statistics Canada table 36-10-0477-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610047701), unadjusted government and pension flow accounts.
- [Statistics Canada table 36-10-0578-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610057801), unadjusted financial transactions by sector.
- [Statistics Canada table 36-10-0580-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610058001), book stocks.
- [Statistics Canada table 10-10-0153-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1010015301), Bank of Canada archived gross issues, retirements and net issues at par. The series ends in 2017 Q4. A window including later quarters has no gross volume statistic.
- [Earlier fiscal sources](../fiscal/sources.md) and the earlier [government and GDP inputs](../public/sources.md). Quarterly nominal GDP uses the seasonal-adjusted national accounts on a quarterly scale as in the model. The unadjusted flows are retained to match financial transactions and gross par issues.

Use the [14 archives required for the PR #19 reference](../fiscal/reproduction.md), in its existing input order, followed by the new fiscal cache. The analysis selects the recorded PR #19 settings by validating the training fingerprint. The maturity, asset and gross issuance goals use only observations ending in 2013 Q4. These are revised observations and the comparisons are retrospective. They do not reproduce information release dates. The 2014 bridge is reported separately. All observation periods end by 2019 Q3.

```sh
umask 077
python3 -B -m studies.fit.rolling.finance_sources /path/to/private-finance-cache --fetch
python3 -B -m studies.fit.rolling.finance_sources /path/to/private-finance-cache
python3 -B -m unittest studies.fit.rolling.test_finance -v
python3 -B -m studies.fit.rolling.finance_replay <14 input paths> /path/to/private-finance-cache --jobs 4 --worlds 16
```

The original-byte captures include request URLs, content hashes and retrieval timestamps and are stored outside Git. Two independent collections on December 30, 2026 yielded identical parsed values for 65 series and 5,873 observations. Unadjusted fiscal accounts are reconciled to the separate stocks and flows without equalizing the reported statistical discrepancies. Gross bill or bond par issues must match redemptions plus net issues within the publisher's rounding precision. All 192 issuer runs completed. For the reference arm, every quarterly closing treasury stock, cash balance, maturity schedule and coupon remainder matched the original run exactly.

Adapted from Statistics Canada under the [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence). This analysis is independent of Statistics Canada and the Bank of Canada.
