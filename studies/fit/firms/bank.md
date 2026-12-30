# Loss-bearing bank

The [bank](bank.py) holds five working-capital loans and seven deposit accounts, one per business and two for households. Every nominal balance is an integer number of currency ticks. Equity is reserves plus loans less deposits and issuer advances. The following are imposed pricing and resolution rules.

## Obligations and recovery

Each quarter accrues the opening coupon using [integer comparisons](../growing/model.py) for the effective annual base rate plus spread. Each business must also repay one percent of opening principal, rounded up. Cash first pays interest, then principal. A borrower short of either obligation defaults before refinancing. The bank takes all its cash, discloses unpaid interest, writes off all remaining principal and recognizes only the interest received. No unpaid interest is capitalized. The [firm transition](model.py) keeps a failed business closed, with idle depreciating assets and no liquidation proceeds. A negative bank equity position stops the path explicitly.

Surviving firms can refinance the scheduled installment and request growth to their working-capital targets. A lower target lets debt run off through ordinary amortization. It does not force an additional cash call.

## Underwriting and rates

- Each borrower's loan can grow up to half its pledged asset value. The extraction lien uses the prior oil haircut. The bank cannot originate past twenty times post-loss capital. Existing overhang stops new loans without forcing another repayment.
- Under Bitcoin and its fixed-stock control, new deposits cannot push total deposits past eight times fixed reserves. Fiat may use issuer advances to bring reserves to one quarter of loans, rounded up, with collateral coverage of twice the advance. The reserve endowment net of advances stays fixed.
- Divide available capacity proportionally among collateral-eligible loan requests. Round allocations down, leaving fewer than five indivisible ticks unissued. The diagnostic separates unmet demand caused by collateral limits from shortfalls in common bank capacity. Defaults and low targets have no unmet new demand.
- At a positive loan balance let `e` be closing equity divided by closing loans. The next annual spread is `0.015 + 0.06 × max(0, 1 − e / 0.25)`. With no loans it is 1.5 percent. The spread can rise with loan growth even without losses. Holding lending fixed, a loss raises the price below the opening 25 percent capital ratio.

## Postings

Issuer coupons return as deposits to the low-wealth household. Negative net interest reduces available bank capital. If retention is enabled, retain positive net interest up to the shortfall from eight percent capital. The high-wealth household receives the remaining profit. New retained earnings can fund future quarters. No outside recapitalization, depositor haircut or interbank lending occurs.

Write `D` for issuance less cash principal repayments, `L` for written-off principal and `R` for retained profit plus any negative net interest. The following exact changes hold for every successful transition.

| Account | Change |
|---|---:|
| Loan principal | D − L |
| Deposits | D − R |
| Bank equity | R − L |
| Reserves less advances | 0 |

The [bank tests](test_bank.py) cover partial recovery, genuine refusals, bank failure, quote and balance identities and identical fixed-stock labels. The [supplier stress](stress.py) follows one lost order through the entire transition.
