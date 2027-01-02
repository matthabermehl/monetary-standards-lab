# What did Canadian overnight futures price in?

At the [December 31, 2026 close](https://www.m-x.ca/en/trading/data/historical?from=2026-12-31&symbol=COA&to=2026-12-31), Montréal Exchange settlements implied a modest rise in compounded overnight funding rates from January to March. The latest published CORRA was 2.87% for December 30, and the latest available overnight policy target was 2.75%.

| 2027 reference month | Contract | Settlement | Implied annual rate | Volume that day | Expiry |
|---|---|---:|---:|---:|---|
| January | COAF27 | 97.220 | 2.780% | 0 | Feb 1 |
| February | COAG27 | 97.195 | 2.805% | 455 | Mar 1 |
| March | COAH27 | 97.110 | 2.890% | 25 | Apr 1 |

January had no reported trades. A settlement can reflect exchange marking conventions. These prices combine expectations, repo conditions, risk premia, liquidity and futures margin effects. They cannot identify individual meeting probabilities, the policy target at month-end or the distribution of investor beliefs. A survey answer measures a different quantity.

## How close were prices to subsequent funding costs?

At each month-end from the [January 2023 launch](https://www.m-x.ca/en/resources/notices/advisory-notices?id=32) through December 2026, take the settlements for the next three separate calendar months. Compare each with its own realized annualized compounded CORRA. Only months ending by the December 31 data cutoff count, so November 2026 is the last scored reference month. Errors below are mean absolute errors in basis points. The last column counts smaller errors than holding CORRA flat.

| Reference month after quote | Scored | Futures | Flat CORRA | Flat policy target | Wins |
|---|---:|---:|---:|---:|---:|
| First | 46 | 2.37 | 4.58 | 4.58 | 26 |
| Second | 45 | 6.30 | 12.39 | 11.94 | 25 |
| Third | 44 | 11.13 | 20.07 | 19.51 | 23 |

Much of the advantage comes from 2024. At the third month, quotes from 2024 missed by 13.90 bp against 43.28 bp for flat CORRA. In 2023 they lost narrowly (12.83 against 12.72), and in 2026 they nearly tied (4.87 against 4.94). Restricting to sessions with positive contract volume leaves just 9, 14 and 6 comparisons. Futures errors there were 2.06, 3.48 and 5.69 bp against 3.58, 8.21 and 9.33 bp for flat CORRA. These small, selected samples and shared outcomes across horizons warrant caution. This retrospective replay uses current historical records. It does not establish real-time vintage integrity, trading profits or any improvement in the annual growth forecast.

## Calculation and data limits

- Use [exchange daily summaries](https://www.m-x.ca/en/trading/data/historical) on the final Canadian CORRA index business day of each month. Subtract the settlement from 100. These summaries are informational. The exchange disclaims official end-of-day status.
- Apply the [one-month contract specification](https://www.m-x.ca/en/resources/notices/advisory-notices?id=32) from the first business day of the contract month inclusive to the first business day of the next month exclusive. Divide the [Bank of Canada compounded index](https://www.bankofcanada.ca/rates/interest-rates/corra/) at the end by its starting value, subtract one and multiply by 36,500 divided by actual calendar days to obtain percent per year. Cross-check each daily index change against the underlying fixing.
- Hold the last [published fixing](https://www.bankofcanada.ca/rates/interest-rates/corra/methodology-calculating-corra/) strictly before the quote date or the latest available policy target through the quote date constant. Apply the same realized business-day calendar to each, multiplying factors of 1 plus rate in percent times days to next business day divided by 36,500. A Friday fixing normally covers three days. Calendar alignment uses realized dates only in scoring.
- The June and July 2023 summaries listed October 2 for COAU23. The contract's September 29 summary confirmed October 3, matching the index calendar. Preserve both dates. Among 46 matured reference months, 31 expiry-day summary marks were available. These differed from the index calculation by up to 0.97 bp in absolute terms, for July 2026. The cause is unresolved. The scoring target is realized funding cost, without attempting to reconstruct official cash settlement.

## Reproduce privately

From the project root, choose a private storage directory outside the checkout. The extra December requests cover truncated half-year responses. Every required month-end contract must be present. The report includes input URLs, SHA-256 digests, 144 observations including pending outcomes, expiry checks and year splits. Keep source files and raw quote records private.

```sh
python -m studies.fit.pulse.pricing "$dest/pricing" --fetch
python -m studies.fit.pulse.pricing "$dest/pricing"
COA_SNAPSHOT="$dest/pricing" python -m unittest studies.fit.pulse.test_pricing
```
