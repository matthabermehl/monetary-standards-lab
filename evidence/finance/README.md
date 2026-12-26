# Synthetic household finance moments

C02 adds a quarterly companion to the Canadian metadata and ingestion work. It measures lending rates, volumes, scheduled debt service and dated mortgage arrears using fictional Ontario chartered-bank mortgage records. The input is a synthetic development cache. The program makes no network requests and carries no Canadian household or lender observation values.

From the repository root, run these commands with Python 3.11 or later:

```sh
python3 -B tools/plan.py verify C02
python3 -B evidence/finance/moments.py --as-of 2019-07-20T00:00:00Z
python3 -B evidence/finance/moments.py --as-of 2019-07-08T00:00:00Z
```

The report covers April 1 through June 30, 2019. Each source selection identifies the newest complete series vintage released by the requested timestamp. A future vintage cannot replace a visible one. The report includes exact geography, coverage, cutoff, period endpoints and selected release timestamps. It marks the missing CMHC validation series explicitly.

## July 20 report and hand calculation

| Output | Computation | Result |
| --- | --- | --- |
| Gross advances | New credit CAD 100,000 and renewal CAD 300,000 | CAD 400,000, of which CAD 100,000 is new credit |
| Advance rate | (100,000 × 4% + 300,000 × 6%) / 400,000 | 5.5% annual |
| End-quarter mortgage balance and rate | CAD 100,000 at 5% plus CAD 300,000 at 6% | CAD 400,000 at 5.75% annual |
| Scheduled debt service | (CAD 3,000 principal + CAD 600 interest) / CAD 40,000 disposable income | 9% of quarterly disposable income |
| Count delinquency at 90 calendar days | A CAD 100,000 loan due April 1 is 90 days past due on June 30. A CAD 300,000 loan due April 2 is 89 days past due | 1 of 2 loans, or 50% |
| Balance delinquency at 90 calendar days | CAD 100,000 delinquent / CAD 400,000 eligible outstanding | 25% |

Dollars are stored as integer cents and annual rates as integer basis points. Interest rates use volume weights for advances and balance weights for outstanding loans. A renewal contributes to gross advances. It contributes nothing to a count of newly financed borrowers. Scheduled debt service includes contractual principal and interest due during the quarter and uses one disposable income record per included household. Actual cash collection, balances and the average of household ratios are distinct measures.

Loan delinquency uses the exact date of the oldest outstanding required payment from the balance snapshot. The denominator is the count or total balance of the eligible positive-balance loans. Both example loans missed one scheduled bill, yet only one reaches 90 calendar days. An unresolved due date is excluded from the known numerator and remains in the denominator. A zero denominator produces no rate.

## July 8 report and private crosswalk

The first stock vintage lacks the CAD 100,000 loan's oldest unpaid due date. The July 8 report leaves both delinquency rates empty. It shows a count-rate interval of 0% to 50% and a balance-rate interval of 0% to 25%. The second vintage made the date available July 12 and does not change the earlier report. A check dated July 1 also reports the advances and loan balances as unavailable as of that time.

To inspect the missing days in a separate file, run the following example. The fresh directory and file remain local. The crosswalk has mode `0600`. This command accepts a new output path outside the repository or in its ignored `private/` directory, and refuses to overwrite an existing file. The normal report never includes loan identifiers.

```sh
finance_private_dir="$(mktemp -d)"
python3 -B evidence/finance/moments.py --as-of 2019-07-08T00:00:00Z \
  --private-crosswalk "$finance_private_dir/crosswalk.json"
```

The crosswalk lists the synthetic loan identifier, unresolved days, its remaining exposure and the missing field's reason. Restore calendar dates from the original authorized ledger before attempting a real validation match.

## Publisher comparison still open

The source register links Bank of Canada rates and advances, Statistics Canada scheduled debt-service and household-sector accounts, and CMHC's Equifax-based delinquency series. Any future comparison needs matching instrument, lender eligibility, geography, reporting date, data vintage and denominator. Compare insured or uninsured mortgages separately where required. Confirm the fiscal quarter mapping, whether balances or counts are reported, and whether days are measured at end of quarter. The example uses calendar quarters and a 90-day convention for a fictional cohort. The publisher coverage and licensed observation values remain unverified. [Canadian evidence source inventory](../catalog/README.md)
