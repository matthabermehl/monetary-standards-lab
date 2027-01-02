# Is the advance a useful estimate of next month’s GDP release?

**Yes, on average.** Across 55 numeric advances, Statistics Canada missed the following monthly growth estimate by 0.149 percentage points on average. Assuming no change missed by 0.280. The advance was closer on 37 occasions. It anticipated eight of 14 negative readings and signalled three declines that did not materialize. With only the more recent data it caught five of 11 declines.

| GDP reference months | Issues | Advance | No change | Latest change | Six-issue mean |
|---|---:|---:|---:|---:|---:|
| Numeric, December 2020 to October 2026 | 55 | 0.149 | 0.280 | 0.355 | 0.295 |
| Without the hand-checked issue | 54 | 0.148 | 0.284 | 0.356 | 0.292 |
| Numeric, January 2023 onward | 36 | 0.136 | 0.200 | 0.284 | 0.192 |
| Treat 15 qualitative estimates as zero | 70 | 0.138 | 0.241 | 0.335 | 0.271 |

All errors are mean absolute percentage-point differences in month-over-month real industry GDP growth. Each row uses identical dates across columns. Signs use unrounded first estimates. A very small decline may appear as zero in a rounded headline. The main sample excludes unquantified releases, which selects against relatively flat months. The final row shows how that affects the finding.

## Measurement

We checked all 72 monthly GDP issues of *The Daily* from January 29, 2021 through December 23, 2026. Each advance covers the month immediately following the last observed month. Divide the last two seasonally adjusted levels **in the following release** to measure the outcome. That denominator can differ from the value previously reported. Compare with zero, the current release’s own last growth rate and the average of six first-reported growth rates through the current issue. The latter uses six archived editions, avoiding later revisions.

- [June 30, 2022](https://www150.statcan.gc.ca/n1/daily-quotidien/220630/dq220630a-eng.htm) links out during maintenance. The [separate bulletin](https://www150.statcan.gc.ca/n1/pub/11-621-m/11-621-m2022010-eng.htm) gave a preliminary May decline of 0.2%. This is a manual input.
- The [December 23, 2022 notice](https://www150.statcan.gc.ca/n1/daily-quotidien/221223/dq221223a-eng.htm) flags a correction to November's preview. Its original value and correction time remain uncertain. Exclude it.
- The [December 23, 2026 advance](https://www150.statcan.gc.ca/n1/daily-quotidien/261223/dq261223a-eng.htm) projects a November decline of 0.1%. This remains open. The archived pages were retrieved retrospectively. Undocumented edits cannot be ruled out.

## Reproduction

Build the 143 monthly windows following the [GDP instructions](nowcast.md). Run the following from the repository root. Use a new external directory for each capture. The first command stores the dated pages and SHA-256 receipts. The second works offline. A receipt identifies downloaded bytes and does not establish that a page never changed.

```sh
python3 -B -m studies.fit.pulse.advance "$advance_archive" "$levels" --capture
python3 -B -m studies.fit.pulse.advance "$advance_archive" "$levels"
```

The [quarterly comparison](preview.md) separately checks whether the advance helps anticipate the first expenditure GDP estimate.
