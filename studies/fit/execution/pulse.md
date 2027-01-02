# A dated view of Canadian activity and markets

Run `python3 -B -m studies.fit.execution.pulse "$external/pulse"` from the checkout. Use the same external folder on each check. This downloads current observations and prints one JSON object with the check time, status by source group and level histories. The program reads no forecast, positions, credentials or trading instructions.

| Group | Public data | Measurement |
|---|---|---|
| Economy | [GDP by industry](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043401), v65201210 | All industries at basic prices, millions of chained 2017 CAD, seasonally adjusted at annual rates. This differs from the expenditure GDP forecast target. |
| Economy | [Real manufacturing sales](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1610001301), v123263908 | Millions of 2017 CAD, seasonally adjusted |
| Economy | [CPI](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000401), v41690973 | All items, monthly index, 2002 = 100, unadjusted |
| Economy | [Labour force survey](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410028701), v2062815 | Unemployment rate, ages 15+, total gender, seasonally adjusted, percent |
| Markets | [Daily observations](https://www.bankofcanada.ca/valet/observations/FXUSDCAD,V39079,BD.CDN.2YR.DQ.YLD,BD.CDN.10YR.DQ.YLD/json?recent=2) | Canadian dollars per US dollar, Bank of Canada overnight target, 2-year and 10-year Government of Canada benchmark yields. Rates in percent. Benchmark yields are supplied by CanDeal for reference. Keep raw observations private and review the source terms before any redistribution. |
| Energy | [Commodity price index](https://www.bankofcanada.ca/rates/indicators/bcpi/), M.ENER | Monthly energy component based on commodity prices in US dollars. This measures a different basket from the consumer energy index. |

Statistics Canada responses join on vector ID, irrespective of response order. Check product, series, coordinate, unit, scale, cadence, status, release chronology and 37 consecutive months. The Bank of Canada supplies 270 observations per daily series. Calendars differ, so compare yields on common dates. The Bank supplies observation dates here without individual publication timestamps. Never treat the first day identifying an index month as the day the figure became available.

## Using successive checks

A successful check indicates when a source was reached. The latest period can still lag. The receipt for each group links to a content-addressed file of requests and original responses. Changed values or statistical release times create a separate edition. Equivalent responses, including reordered rows, reuse the earlier file. Dated receipts in `checks/` record changes of edition or failure status. The first successful local check only establishes when the data were observed here. A later check cannot reconstruct intermediate updates missed while offline.

A retrieval or validation failure marks its group and returns the last successful data with the original check time, or no rows for a group without prior data. The process returns a failure status. An invalid existing archive is a hard error. Preserve the last good view, investigate the source or archive and rerun. Keep this local reference separate from the locked call. Avoid joining latest revised releases to historical forecasts.

Compare the mean real GDP level over the latest three months to the mean over the preceding three. Repeat one block earlier to assess direction. These are changes over three months, without annualization. A before-and-after comparison can place a dated trade event alongside activity, but overlapping shocks, prior expectations and revisions confound the comparison. No macroeconomic or investment return forecast follows from that association.

Test with `python3 -B -m unittest studies.fit.execution.test_pulse`. Data are adapted from Statistics Canada and the Bank of Canada. No endorsement is implied.
