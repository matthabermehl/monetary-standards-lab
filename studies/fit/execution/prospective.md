# Will the provincial release anticipate revisions again?

**The 2027 test is pending.** The first input is the September 30 Canadian forecast. The test concerns revisions to the four published growth rates in 2026. The existing one-year forecast and its error ranges stay unchanged.

The [prior study](../disclosure/lead.md) found seven recent opportunities. The two releases share data and all four quarters in a year share one adjustment. Count this as one further event, including a zero adjustment, a loss or a tie. A single success would leave reliability unresolved.

## Fixed comparison

On January 2, 2027 at 16:17:50.493332 UTC, the local registration recorded the publication window, GDP table, scoring criterion and hashes of the [headline extraction](../disclosure/lead.py), [projection](../disclosure/watch.py), growth and [scoring](prospective.py) functions. The registration file has SHA-256 digest `3756323d3cb2f57483bbb98cdfe54a29c942d5170f3a79824a3e3e239da0bbd3`. This identifies the original local file. The clock is local and has no independent timestamp authority.

Use the first September snapshot fetched by the [live monitor](../signals/live.md), including its source receipts and observation time. An October capture or one through November 8 is explicitly late for September and can still precede the notice. A replay, later revision or capture on or after November 9 cannot replace it. All cutoff dates use Toronto time.

* The [provincial publication plan](https://www150.statcan.gc.ca/n1/daily-quotidien/261105/dq261105a-eng.htm) gives November 9. After publication, take the Canada real GDP growth headline for 2026. Subtract 2026 growth computed from the September vintage's annual totals and rounded to one decimal place. Add the difference in percentage points to each previously published 2026 quarterly year-over-year growth rate.
* The [national calendar](https://www.statcan.gc.ca/o1/en/the-daily/upcoming-releases) gives November 30. No new entry is eligible that day or later. Before entry check that the calendar still matches and [current national accounts](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610010401) still end in Q2. A changed schedule, missing headline or changed format requires review. A release already covering Q3 closes the test.
* On or after November 30, use the first Q3 edition of [table 36-10-0431-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043101). For each 2026 quarter compute 100 × (2026 level / corresponding 2025 level − 1) using the same release member for both levels. Record both absolute errors per quarter and their four-quarter means in percentage points. A missing edition stays pending. A date mismatch stops scoring.

## Run from the checkout

Choose a persistent private output directory and the existing live stream outside the checkout. Run before the notice to register the rule. Repeat after the September fetch, after the provincial notice and after the national release. The poller reads the existing stream without starting another forecast or scheduling itself.

```sh
python3 -B -m studies.fit.execution.prospective poll --live "$live" --out "$out"
python3 -B -m unittest studies.fit.execution.test_prospective
```

Keep the same output directory. The protocol, baseline, forecast and score each have a record, its digest and hashes of their supporting files. Later records refer to earlier digests. Save the forecast digest independently when issued. If the September archive is inaccessible, correct the path and retry before close. A missed window leaves a final missed record. Repeated successful polls reuse existing records. On failure inspect the source and retry within the window. Never supply an earlier clock or alter the saved call. The November 9 reader checks English Daily article suffixes a through f and requires the correct date, title, year and unique national real rate.

## Historical rehearsal only

Use the existing [volume captures](../signals/acquire.md) and [provincial archive](../disclosure/lead.md). This offline command writes only to `rehearsal-2025` in the supplied directory. Use a fresh directory for an independent rerun.

```sh
python3 -B -m studies.fit.execution.prospective rehearse \
  --volumes "$volumes" --provincial "$provincial" --out "$out"
```

The [November 6, 2025 headline](https://www150.statcan.gc.ca/n1/daily-quotidien/251106/dq251106a-eng.htm) shifted each 2024 rate by +0.4 percentage points. Against the November 28 national edition, the unchanged rates missed by 0.491 points on average and the adjusted rates by 0.183. All four rows reproduce the earlier study. The rehearsal uses known outcomes and supplies no new prospective observation.
