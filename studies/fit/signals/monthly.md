# Canadian monthly indicators

Run this check from the checkout with Python 3.11 or later, curl and Toronto time zone data. Choose a private directory outside the checkout on a local Linux or macOS filesystem. Repeat with the same directory to check for new data.

```sh
umask 077
python3 -B -m studies.fit.signals.monthly "$scratch/monthly"
```

The command shows the latest available reading from each feed. The reference dates can differ. No reading changes a quarterly forecast, determines a forecast error or reconstructs information available at a past release.

| Indicator | Reading and comparison |
|---|---|
| [Statistics Canada CPI, 18-10-0004-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000401) | Canada all-items index, v41690973, 2002 = 100, unadjusted. Compare the latest month with the same month a year earlier. Seasonal movements affect the one-month comparison. |
| [Statistics Canada manufacturing sales, 16-10-0013-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1610001301) | Shipments across Canadian durable and non-durable goods, v123263908, millions of constant 2017 Canadian dollars, seasonally adjusted. Compare the latest month with the previous month and a year earlier using today's revised series. |
| [Bank of Canada target overnight rate, V39079](https://www.bankofcanada.ca/valet/observations/V39079/json?recent=50) | Latest business-day target in percent. Subtract the last available rate in the preceding calendar month and multiply by 100 for the net change in basis points. This can combine several decisions. |

Three [Statistics Canada WDS](https://www.statcan.gc.ca/en/developers/wds) requests verify table definitions, series identities, units and 13 consecutive months per series. The last observation must match the table’s end date when supplied. Growth is 100 times the latest level divided by the comparison level, minus 100. WDS release times can be later updates. Explicit offsets take precedence, otherwise timestamps use Toronto time. The monitor records UTC equivalents alongside original responses. Valet supplies observation dates for the latest 50 readings without a release clock. The target series carries through weekday holidays. The check requires all 50 consecutive weekday readings, so a missing month-end observation cannot silently move the comparison to an earlier date. Inspect the dates for publication lags, especially around holidays. Unchanged data alone cannot distinguish a quiet period from a stale publisher feed.

A successful check returns JSON and writes `latest-check.json` with retrieval times. Each numbered directory under `editions/` retains the four original responses, their requests, hashes and retrieval times in `manifest.json`, and derived readings in `summary.json`. The first capture is `initial`. Changed bytes create an `updated` edition, even for metadata changes. Identical downloads report `unchanged` and keep the original clocks. Only the latest check receipt is replaced. Keep the editions together and read-only.

Use results only after a successful exit. A handled failure writes `failed` to the check receipt and leaves the previous editions intact. Retry network failures and incomplete releases after the publisher recovers. Inspect definition changes, regressing observation or update dates, superseded responses and file integrity errors before continuing. A first capture cannot prove publisher freshness, and distinct corrections with the same source clock have no verifiable publication order.

Run the offline tests with `python3 -B -m unittest studies.fit.signals.test_monthly`.
