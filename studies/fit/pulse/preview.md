# Does the advance estimate improve quarterly GDP tracking?

**During the quarter, using Statistics Canada’s advance reduced mean absolute error from 0.452 to 0.325 percentage points.** It was closer to the first expenditure figure in 25 of 35 issues across 21 quarters. After quarter-end, the advantage narrowed to 0.011 points. With two months already reported, the advance actually raised average error slightly.

| Issue timing | Issues | Flat carry | With advance | Advance wins |
|---|---:|---:|---:|---:|
| During target quarter | 35 | 0.452 | 0.325 | 25 |
| After quarter-end | 19 | 0.311 | 0.300 | 10 |
| All matched | 54 | 0.402 | 0.317 | 35 |

The same comparisons grouped by available information give a different split. A release can cross a quarter boundary depending on its publication date.

| Target months reported | Issues | Flat carry | With advance | Advance wins |
|---|---:|---:|---:|---:|
| None | 18 | 0.614 | 0.409 | 13 |
| One | 18 | 0.329 | 0.262 | 13 |
| Two | 18 | 0.264 | 0.279 | 9 |

## What was compared

Match the [monthly advance](advance.py) to the [industry bridge](nowcast.md) by exact publication date, advance month and target quarter. The baseline carries the last observed monthly level forward. Apply the advance percentage once to that level, then carry the result through quarter-end. Both calculations use the same dated prior-quarter denominator. Score against nonannualized quarter-over-quarter growth in the first expenditure release after issue. The later monthly outcome never enters the calculation. Only advances for months inside the target quarter qualify.

Of 72 issues from January 2021 through December 2026, 15 had only qualitative guidance, one had corrected wording and two awaited quarterly publication. Each is listed separately in the report and excluded from both scores. Removing the [manually verified May 2022 advance](https://www150.statcan.gc.ca/n1/pub/11-621-m/11-621-m2022010-eng.htm) leaves 53 comparisons with errors of 0.405 and 0.320. Restricting to target quarters from 2022 onward gives 0.302 and 0.255 across 43 issues.

The 54 comparisons cover 23 distinct quarters. Repeated estimates of one quarter share an outcome. These are retrospective, release-dated comparisons of fixed rules, with no fitted weights or independent holdout. They support showing the advance alongside the baseline. They do not establish a reliable gain at every stage or validate the baseline error band for the advance.

## Reproduce offline

Use the advance report, the directory with the bridge history and extended monthly levels, and an external output directory. The result is `report.json` with sources, matched rows, exclusions and scores.

```sh
python3 -B -m studies.fit.pulse.preview "$advance/report.json" "$nowcast" "$output"
python3 -B -m unittest studies.fit.pulse.test_preview -v
```
