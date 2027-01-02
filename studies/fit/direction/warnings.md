# Did several weak indicators give an earlier warning together?

**The combined estimate improved the probability score at one month, but it changed none of the alerts at that stage.** Treat it as a research comparison. The quarterly GDP estimate and annual forecast are unchanged.

We compared the same 39 quarters from 2017 Q1 through 2026 Q3, eight of which had negative growth in the first expenditure GDP release. Each row is a separate replay of those quarters. Lower binary Brier scores mean smaller average squared errors in contraction probability. An alert requires a probability of at least one third.

| Months of the target quarter reported | GDP score | Combined score | GDP hits / false alarms | Combined hits / false alarms |
|---|---:|---:|---:|---:|
| 0 | 0.14500 | 0.14936 | 1 / 0 | 2 / 1 |
| **1, primary** | **0.11975** | **0.11104** | **5 / 2** | **5 / 2** |
| 2 | 0.11993 | 0.12388 | 4 / 2 | 3 / 1 |

At one month the mean probability barely moved, from 16.16% to 15.93%, while 20.51% of quarters contracted. The paired difference in Brier scores was −0.00870, with a 90% circular four-quarter block resampling range of −0.01741 to −0.00149. Omitting 2020 and 2021 retained a −0.0110 difference. The releases tell us more about where to move a probability in this sample than about when to call a downturn.

## How fragile was the result?

- Excluding insolvencies, the one-month score was 0.10990. Delaying insolvency evidence seven days gave 0.10813. Including [credit surveys](credit.md) gave 0.11220. The credit series uses revised histories and some estimated dates.
- We added two simple checks after seeing the scores. Moving the GDP estimate one quarter of the way toward 20% risk gave 0.12250. Raising every GDP probability by five percentage points, capped at 100%, gave 0.11783. The combined rule’s paired range against this latter alternative included zero.
- 2026 Q1 alone accounted for about 47% of the improvement. Omitting that quarter put zero inside the paired range against GDP. These exploratory checks share data. A range from one comparison cannot establish an advantage after trying multiple combinations.

For 2026 Q4, at the December 23 cutoff, new orders were falling but employment, hours and rail readings were positive and business filings were down year over year. The mechanical adjustment moved the GDP estimate of contraction from 34.0% to 29.0%. Excluding business filings gave 30.7%. These variants cross the alert threshold in the current unresolved quarter. The original estimate remains the reference.

## What was available at the cutoff?

Use the [monthly GDP probabilities](../pulse/conditional.md) at the close of each issue day. Each family contributes once, using the newest eligible observation released in the preceding 45 days inclusive. Use a strict majority of adverse readings for the labour vote. A fall in [employment or hours](labour.md) is adverse. Missing hours leave employment as the only observation. This happened on 18 of 39 primary dates. Declining [new orders or railway tonnage](industry.md) each contribute a separate adverse vote. Use monthly changes for employment, hours and orders, and year-over-year changes for freight and business insolvencies. Rising insolvencies are adverse.

Set adverse votes to +1 and other observed votes to −1. Add ten percentage points times the mean vote to the GDP probability, clipping at zero and one. Require at least two families. The credit sensitivity adds one combined lending and business vote with a 130-day release window. This rule was set before scoring the combination, with component studies already underway. These are retrospective comparisons on a familiar sample.

### Insolvencies

The [Office of the Superintendent of Bankruptcy](https://ised-isde.canada.ca/site/office-superintendent-bankruptcy/en/insolvency-and-ccaa-statistics-canada) provides 142 monthly releases from January 2015 through October 2026. Compare business bankruptcies and proposals with the same month a year earlier. In [September 2022](https://ised-isde.canada.ca/site/office-superintendent-bankruptcy/en/insolvency-statistics-canada-september-2022), the national business row of Table 3 gives 285 versus 208. Other pages report the annual change in the highlights.

The pages give modification dates. The original publication date is uncertain, particularly for pages edited in batches. Use the modification date as a proxy and exclude pages more than 120 days after month-end. This retains 108 pages and provides a usable observation on 28 of 39 primary dates. The separate dated-only comparison omits the entire series. Keep the dated archive for this replay, since re-downloading a modified bulletin may change the eligible set.

## Replay

Use the previous pulse directory and the new external study directory. Build the labour, industry and credit series following their notes. Use a new external folder for the federal archive. Omit the capture flag for an offline replay.

```sh
python3 -B -m studies.fit.direction.insolvency "$dest/insolvency" --capture
python3 -B -m studies.fit.direction.warnings "$GDP_PULSE/conditional/report.json" "$dest" "$dest/warnings"
python3 -B -m unittest studies.fit.direction.test_warnings
```
