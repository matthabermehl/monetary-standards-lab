# Working-capital underwriting for approved projects

The [adaptive model's credit diagnosis](../adaptive/diagnosis.md) found that last quarter's equipment bill can constrain a recovery. This experiment budgets today's approved external invoices and tests whether the borrower could repay a line from this quarter's collections while covering the next debt installment. The same rule applies in F, B and K. It uses the same firm-level training ratios and the same bank in each arm.

## Quarter sequence

1. Quote term lending and determine who survives opening service using the [existing bank](../firms/bank.py). Service uses the previous policy rate and opening spread, including the bank's exact coupon and rounded-up 1% principal installment. The measured term limit retains the training operating margin and requires projected interest coverage of half the historical ratio or one, whichever is higher. Existing debt above the term limit may run off. The resulting provisional spread goes to the project screen. Both the opening bank and provisional settlement are immutable.
2. Split the approved project lots across suppliers using the same integer apportionment and supplier weights as market clearing. Subtract self supply before pricing invoices. Compute the line request from planned wages and these invoices less the provisional post-service cash balance. A firm that missed opening service cannot draw.
3. Forecast receipts from the previous quarter's final sales lots and the external orders approved for this quarter that buyers could pay for from opening cash after contractual service, planned payroll, and projected next service on quoted debt. Ration this part of a buyer's orders in the same proportions as the market. Supplier forecasts use half of combined final and external orders, rounded down, and at most inventory plus planned production less the supplier's own equipment allocation. Value the resulting lots at today's price. Cash backing limits the circular dependence of one line on another, and the haircut allows for weaker demand and execution. These are imposed forecasting rules.
4. Cap any line by the exact tick inequality below. Include next installment on the full core balance and proposed draw. The current policy rate and an upper bound on the post-funding spread price this installment. The spread bound follows from possible loan balances and bank equity before retention. The test reserves debt service even if the borrower expects to repay the line by quarter end.

   ```text
   line + next_coupon(core + line) + ceil((core + line) / 100)
       <= estimated_realizable_receipts
   ```

5. Settle eligible term and operating requests from the opening book through `Book.fund`. The bank retains its collateral, equity, reserve, issuer advance and loss rules. A qualifying line can therefore receive a partial draw. If no line qualifies, the term quote is the final funding outcome. Term-only and final funding never both enter the ledger. Only debt issued above the core target is treated as operating credit.
6. Repay the line from actual collections under the existing sweep priority. The underwriting returns an installment estimate for sizing optional commitments and a dividend cash buffer at least as large as that estimate. The stress estimate uses the full funded balance and spread before line repayment. Actual next service uses the closing balance and closing spread after repayment, with the current policy rate. A missed installment causes immediate default. The replay reports scheduled and collected amounts separately for the 18 linked quarter pairs. A payment below a stress estimate can still cover the entire bill. The bank charges ensuing losses to the same balance sheet.

The invoice and service diagnostics are integer nominal ticks. The difference between the requested line and the amount eligible under the receipt test is the underwriting cut. Collateral and shared bank rationing remain distinct diagnostics in `Funding`. There is no change to the earlier studies' lending rule. The haircut and stock forecast need sensitivity analysis before interpreting model comparisons.

## Synthetic verification

From the repository root, run the following checks.

```sh
python3 -B -m unittest discover -s studies/fit/renewal -p test_underwriting.py -v
python3 -B -m unittest discover -s studies/fit/firms -t .
python3 -B -m unittest discover -s studies/fit/adaptive -t .
```

The cases include a new approved invoice after zero prior purchases, an extreme project with a maximum serviceable partial draw, cashless self supply, unfunded buyer orders, losses on a missed opening installment, fixed-stock reserve rationing and a measured term-coverage cut.
