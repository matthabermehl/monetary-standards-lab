# What do the monthly figures imply for Canadian GDP?

**Growth was close to zero in the 2026 Q4 estimate available on January 2, 2027.** Holding October’s level through December gives **+0.054%** versus Q3. The historical error range goes from **−0.385% to +0.493%**. Applying [Statistics Canada’s preliminary November change of −0.1%](https://www150.statcan.gc.ca/n1/daily-quotidien/261223/dq261223a-eng.htm) and holding November flat through December gives **−0.013%**. Both signs are plausible. The preliminary figure is a separate sensitivity calculation with no error band of its own.

Q4 ended December 31 and still awaits its first expenditure estimate. The [monthly GDP table](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043401) on December 23 contained only October for Q4. With no 2027 Q1 observations, extending October through March produces **0% by construction**. A fixed growth trend did better historically at this early stage. The next monthly release can change both estimates by revising past months and reporting November.

## How the bridge works

Use seasonally adjusted real GDP. Within one dated industry release, fill each missing month through the target quarter with the last reported level. Divide the target quarter’s three-month average by the previous quarter’s average, subtract one and multiply by 100. The annual rate scale of the two levels cancels. The answer is **quarter-over-quarter percent, without annualization**. For example, Q3 monthly levels of 100, 100 and 100 followed by October at 103 imply 3% if November and December stay at 103.

The target uses the two adjacent expenditure GDP levels in the first quarterly release covering the target. That release can revise its denominator. Industry GDP at basic prices and expenditure GDP at market prices measure activity differently, so this is a proxy even with good monthly information. The separate one-year forecast and its grading remain unchanged.

## What the replay found

Mean absolute error in percentage points. Each row compares the same target quarters across methods. The controls predict zero growth, repeat the last published quarterly expenditure growth, or convert a 2% annual trend into 0.4963% quarterly growth.

| Monthly information at issue | Quarters | Bridge | Zero | Last | Trend | Within historical band |
|---|---:|---:|---:|---:|---:|---:|
| Prior quarter, one month | 46 | 1.031 | 1.031 | 1.490 | 0.882 | 30/37 |
| Prior quarter, two months | 46 | 0.951 | 1.031 | 1.490 | 0.882 | 29/37 |
| Complete prior quarter | 47 | 0.677 | 1.012 | 1.293 | 0.877 | 28/39 |
| One target month | 47 | 0.427 | 1.012 | 1.293 | 0.877 | 30/39 |
| Two target months | 47 | 0.319 | 1.012 | 1.293 | 0.877 | 30/39 |

Once one or two target months were available, the bridge beat the trend on 32 and 36 of 47 quarters. Excluding 2020 and 2021, the corresponding errors were 0.228 and 0.180 versus the trend’s 0.327. With only the completed prior quarter the ranking reversed in this subset, 0.351 versus 0.327. The full replay retains large misses, including 4.58 points in 2020 Q2 with one month reported.

For the band, sort absolute errors for earlier targets at the same stage whose first releases were available by the issue date. After eight such outcomes, take rank ⌈0.8 × count⌉, counting from one, and add and subtract that error from the estimate. A same-day release counts at the end of the release day. This describes historical dispersion. Coverage can change, especially around shocks. Live bands use the supplied history, which ends at 2026 Q3 in this study. Refresh that archive before expecting new outcomes to affect the bands.

## Evidence and reproduction

The [industry release archive](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610049101) identifies each edition by its Release dimension. The archive’s later maintenance date is distinct from that edition. The [quarterly expenditure archive](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043101) supplies first releases. The replay uses 141 monthly issues from March 3, 2015 through October 30, 2026. It resolves targets from 2015 Q1 through 2026 Q3, starting in 2015 Q2 for the two earlier stages. Each monthly issue supplies a fresh denominator. No later monthly edition fills an earlier gap. The last month of the target quarter appears alongside the expenditure release and cannot serve as an advance forecast. The 233 rows include repeated targets at different horizons. This retrospective exercise has no independent holdout.

From the repository root, set the paths to the verified rolling accounts, signal volumes, early expenditure archive, disclosure industry cache and an external results directory. Use `--capture` only for the first collection of the extra industry months. Subsequent runs replay the saved responses offline.

```sh
python3 -B -m studies.fit.pulse.nowcast "$rolling" "$volumes" "$early" "$industry_cache" "$output"
python3 -B -m unittest studies.fit.pulse.test_nowcast -v
```

The command writes monthly windows to `industry.json`, release-dated forecasts and outcomes to `history.json` and comparison tables to `summary.json`. Pass the decoded history list and a validated [indicator snapshot](../execution/pulse.md) to `nowcast.live(snapshot, history, advance)`. The optional preview must identify the very next month and the same release date. Stages −2 and −1 denote incomplete prior quarters. Stages 0, 1 and 2 count observed target months. The active quarter is the first one without a complete set of monthly figures. Its pending status assumes the quarterly and third monthly releases stay synchronized, as in this archive. Check the expenditure release directly for settlement.

## Complete the monthly comparison through December 2026

The quarterly backtest stops before the November 30 release. For the separate advance comparison, append that archived release’s July–September levels and the December 23 release’s July–October levels. In each window the last two levels give the monthly change as first reported, including any revision to its base. The second window cannot replace the first.

Use the saved November archive and the original December 23 economy edition from the indicator monitor. The December input is the content-addressed raw economy file, distinct from the mutable latest receipt. This replay used `705edadd67e9f4c6d0d5a2f40ce72b6d2e551a5d021c8b0de8346234df4b3e50.json`. Set `levels` to a new external file. Add `--capture` to the first command only when collecting the November archive into a new directory.

```sh
python3 -B -m studies.fit.pulse.tail "$output/industry.json" "$november_archive" "$economy_edition" "$levels"
python3 -B -m studies.fit.pulse.advance "$advance_archive" "$levels"
```

The first command verifies the November release member and dates, the December file fingerprint, request, series, publication times through December 23 in Toronto and final reference months. It also checks the sequence of 143 windows. The second command checks the dated advance pages and writes the comparison report. The December 23, 2022 preview of November 2022 is marked corrected and excluded from advance scores. That exclusion leaves the monthly industry levels intact. The December 23, 2026 preview remains unresolved.
