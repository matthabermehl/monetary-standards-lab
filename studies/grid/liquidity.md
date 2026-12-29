# Bank re-lending and a prefunded stabilization fund

This one-window synthetic screen follows a bank, settlement authority, outside depositors and a ring-fenced fund. Balances and flows are nominal units. Posting uses integer hundredths of a unit. CPI is a one-window percent change. The screen provides accounting examples and conditional mechanisms. It supplies no estimates of monetary transmission, real inflation, optimal reserves, fiscal incidence, financial stability or welfare.

## Posting and loan limits

The bank opens with 80 in loans, 30 in settlement reserves, 100 in deposits and 10 in equity. The public starts with zero direct settlement cash. The sole opening difference across fund budget sizes is already segregated settlement cash and the corresponding adjustment to the opening base stock. Within each budget compare funded interventions with the same budget left idle. Historical contributions and closing unspent balances remain visible in the selected payer and fund accounts.

1. A borrower pays 10 of principal from a deposit at the same bank. Both deposits and loans fall by 10. A separate default of 0 or 3 writes down loans and equity. Defaults have no immediate deposit effect. Loss recognition has no recovery expense or collateral proceeds.
2. The chosen fund policy posts. Then existing depositors request conversion into directly held settlement cash. The bank uses its cash and any permissible emergency advance. Paid claims become public cash. Unmet redemption is frozen at par as a separate portion of the remaining deposit liability and excluded from spendable transaction money. An unpaid request halts new lending.
3. The bank admits partial lending up to requested demand, minimum equity of 10% of loans, minimum reserves of 20% of all remaining deposit liabilities, and the selected rule. Both prudential ratios apply after origination. Insufficient headroom stops new lending, and any inherited shortfall remains visible. A loan creates a usable deposit one-for-one. Newly issued deposits stay at the same bank during this window, so there is no outgoing reserve transfer on their first use. Additional consumption orders are a separate forecast calculation within a closed deposit network.
4. The bank reconciles reserve and loan assets against deposits, equity and the issuer advance. The base closes at bank reserves plus public cash plus fund cash, including the fund's committed balance once. Its change equals the reserve advance. Transaction money is public cash plus unfrozen deposits, with bank and fund reserves excluded.

The screen compares five rules with fixed opening denominators.

| Rule | Limit |
| --- | --- |
| None | Prudential limits and demand still apply. |
| Net transaction money | Closing spendable transaction money can rise by 2.5% of 100, or 2.5 units. With no direct transfers or frozen balances, 10 of repayment frees 10 units of room and permits up to 12.5 of gross lending. |
| Net bank credit | Closing loan principal can rise by 2.5% of 80, or 2 units. With 10 repaid, no default and no mortgage transfer this permits 12 of gross lending. A write-off frees room under this rule while destroying capital. After 3 of defaults, 7 of equity against 67 of loans allows only 3 of new lending at 10% minimum capital. |
| Gross bank credit | New lending can total 2.5% of opening loan principal, or 2 units. Repayment creates no gross quota. |
| CPI forecast | The bank permits lending while its forecast for the window is at or below 2.5%. Realized prices are evaluated separately. |

The illustrative spending response adds 0.40 nominal units of consumption orders per unit of gross credit and 0.60 per unit transferred directly to households or pensions. Each additional order unit adds 0.5 percentage points to a 0.5% forecast, representing a fixed stylized price response to demand. A surprise of −1 or +1 percentage point shifts realized CPI after the loan decision. Thus a forecast exactly on target at 10 of uninterrupted gross lending can realize 1.5% or 3.5%. Other rules can also hit or miss the CPI target. Already authorized spending can push the forecast or a monetary aggregate above its limit before lending. The model then denies new lending and reports the remaining excess.

`first_limit` reports the lowest effective lending capacity when demand is denied. In a tie the sequence is failed redemption, capital, reserves, then the selected ceiling. A working bank that satisfies demand reports `demand`. `rule_excess` is the positive realized excess of the selected ceiling in nominal units for credit and money, or percentage points for CPI. `cpi_gap_pp` always reports the signed realized CPI gap.

## Authority and the finite fund

The fixed regimes are a Bitcoin settlement base, an otherwise identical conventional fixed-stock comparator and a fractional deposit issuer explicitly redeemable in Bitcoin. All three allow the same runnable bank deposits and have identical numeric results by construction. A base-money cap does not itself prohibit bank-issued transaction claims. No distinction between them in this example can identify differences in adoption, costs, enforceability or mining. The fiat counterfactual can issue settlement reserves only via a withdrawal-triggered bank advance in this stage. Up to 24 of surviving old loans is eligible collateral at a 50% haircut. The issuer lends the amount needed for redemption and the post-redemption 20% reserve floor, subject to that collateral cap. The advance creates an issuer asset and a matching bank debt. This stylized advance carries no fees or interest in the window and repayment lies beyond it.

The fixed arms lack this issuance channel. Prefunding instead uses prior premium contributions or previously earmarked fiscal receipts from the named payer. One policy use is chosen per row. There is no replenishment, residual buyer, subsidy escalation or current levy. The direct payments can add spendable transaction balances by releasing reserves which had been excluded from the transaction aggregate. They create no additional settlement stock.

| Fund use | Request and posting |
| --- | --- |
| No intervention | Cash stays restricted and available. |
| Recapitalization | Up to 6 paid from the fund to bank reserves and added to bank equity. The fund receives no priced bank asset or recovery in this version. |
| Mortgage relief | Up to 6 paid directly from the fund to the bank to retire otherwise performing legacy principal. Loan balances fall and reserves rise. |
| SME guarantee | Up to 4 committed before losses are known, covering half of eligible default losses up to the commitment. All modeled defaults are eligible for this policy. Payout reimburses the bank after the write-down. Remaining commitment stays ring-fenced and cannot finance new uses. There is no underwriting or risk-weight change. |
| Household transfer | Up to 15 paid as direct spendable cash. |
| Pension support | Up to 6 paid as direct spendable cash to pension beneficiaries. The direct-payment mechanism uses the same spending response as household transfers. |

`fund_spent` is cash paid during the window. `fund_available` is cash available for a further policy assignment after payout and commitments. A zero value signals exhaustion of assignable resources. `fund_unmet` is the unfilled requested program payout or guarantee commitment. `unfunded_guarantee_claim` measures the realized shortfall under the unfilled commitment and overlaps with it, so the two are reported separately. Guarantees count cash paid and ring-fenced cash in separate fields. The screen reports nominal cash cost and remaining exposure, with no assumed service benefit or valuation of the opportunity cost.

For example, a 34-unit redemption against 30 reserves leaves 4 failed in the fixed base baseline. The fiat advance can issue 12 when collateral qualifies and clears that redemption, but the remaining 8 of reserves against 56 of deposits still leaves a 3.2-unit reserve shortfall, blocking new loans. A 2-unit recapitalization after a 3-unit credit loss restores equity to 9 and increases capital-based lending room from 3 to 23, enough for demand of 18 if there is no withdrawal or ceiling. The fund is exhausted and 4 of its requested recap remains unfunded. This is a transfer from the prefunded balance, with no new base issuance.

## Re-lending by pure transfer

The separate `funded_transfer()` fixture opens with 10 in directly held settlement cash at an old borrower and a 10-unit private loan receivable at the lender. The old borrower repays 10. The lender gains the same 10 cash and closes the old loan. The lender then transfers cash against a new receivable of up to 10. A direct saver owns the lender assets outright. In the term-pool version an investor instead holds a 10-unit book claim on the nonredeemable pool, which owns the cash and loans. The claim is excluded from transaction money and is valued only at opening book principal here. No additional subscriptions or leverage are allowed. Settlement cash totals 10 throughout both controls. Gross lending meets demands of 7 and 10 and leaves 2.5 unserved at demand of 12.5. For comparison, runnable bank deposits under the net-money rule permit a 12.5 advance on the stated bank balance sheet and add a net 2.5 in transaction money after the 10-unit repayment. These are mechanism fixtures with different opening balance sheets.

## Reproduction

Run `python -B -m unittest studies.grid.test_liquidity` from the repository root. `cases()` yields deterministic inputs for the sequential grid runner. It crosses opening loan demand of 7, 10, 12.5, 18 or 40 with both default values and the rule and authority settings. The additional withdrawal screen uses requests of 12, 22, 34 and 48. A crossed funding screen uses budgets of 2, 8 and 15 and includes idle fund controls with the same funding source. The forecast-error screen holds demand at 18 and varies its unseen price shock. Cells are equally visible and carry no probability weights.
