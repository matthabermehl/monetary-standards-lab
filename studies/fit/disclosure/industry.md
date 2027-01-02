# Did monthly industry estimates warn of the GDP revisions?

**Only weakly in the fall.** Across 47 quarterly releases, carrying forward the latest published expenditure growth rate beat adjusting it by the intervening change in industry growth. The adjustment helped in 10 of 12 fall releases for the most recent quarter. It missed the size of both large revisions that changed the [earlier forecast scores](vintages.md#why-two-november-releases-accounted-for-846).

| Next expenditure release | Forecast targets already published | Industry update, summed points | Actual expenditure revision, summed points |
|---|---:|---:|---:|
| Nov 29, 2024 | 6 | +0.163 | +1.498 |
| Nov 28, 2025 | 10 | −0.028 | +4.703 |

These rows keep the original 2023 Q1 to 2025 Q4 targets, including only those known before each release. They sum revisions to overlapping growth rates. For example, on August 29, 2025, annual growth in 2025 Q2 was 1.215% by expenditure and 1.083% by industry. Industry growth moved to 1.109% on September 26 and 1.085% on October 31. The unrounded change of +0.0014 points gave little warning of the +0.385 point expenditure revision in November.

## Testing what changed between releases

For each [quarterly expenditure release](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043101) from March 3, 2015 through August 28, 2026, take the same day's [all-industry GDP edition](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610049101) and the next two monthly editions. The second update always preceded the next expenditure publication by at least 28 days. Both series use Canadian seasonally adjusted chained volumes at annual rates. Within each edition divide the target quarter's level by its year-earlier level, subtract one and multiply by 100. Average the three months in each industry quarter first. Only quarters already published at the start can enter the comparison.

The industry rule transfers the change in that growth rate point for point. The calendar rule averages earlier expenditure revisions for the same target age and release group, starting with the [national archive](vintages.md) in 2012. Fall means the release covering Q3, including early December dates. The combined rule adds the industry change to the calendar forecast. The table shows mean absolute error in percentage points for the **most recently published quarter**.

| Releases | Count | No change | First industry update | Both updates, net | Calendar | Calendar plus net update |
|---|---:|---:|---:|---:|---:|---:|
| All | 47 | 0.127 | 0.136 | 0.137 | 0.127 | 0.134 |
| Fall | 12 | 0.264 | 0.222 | 0.230 | 0.253 | 0.217 |
| Fall excluding 2020–21 from scoring | 10 | 0.174 | 0.158 | 0.165 | 0.156 | 0.144 |
| Other | 35 | 0.080 | 0.106 | 0.105 | 0.084 | 0.106 |

The 2020 and 2021 fall releases account for 78% of the net fall error reduction from the two updates alone versus no change. Substituting industry growth directly gave 0.343 points of error across all 47 at the initial date and 0.356 after both updates. [Statistics Canada explains](https://www150.statcan.gc.ca/n1/daily-quotidien/250328/dq250328a-eng.htm) that industry estimates incorporate survey and administrative information monthly. Basic prices, market prices and different chaining methods can produce persistent differences. This comparison cannot identify the contribution of a particular survey or tax record.

Across the latest **12 previously published quarters** per release the net industry update improved fall error from 0.251 to 0.248 points, but raised overall error from 0.077 to 0.081. For the [calendar study's 44 releases](vintages.md#what-could-the-release-calendar-predict), average the 12 signed changes **before** scoring. Adding the update to the calendar forecast raised error from 0.05311 to 0.05347 points overall and reduced it from 0.16568 to 0.16069 in 11 falls. Overlapping targets and few falls limit inference. Keep the update as a diagnostic. These retrospective tests leave the forecasts unchanged.

## Reproduction

Prepare the three [expenditure archives](vintages.md#reproduction) first. With Python 3.12 and curl, use a fresh private folder outside the checkout. For offline replay omit `--capture` and select a fresh output path in place of `industry-results`.

```sh
umask 077
python3 -B -m unittest studies.fit.disclosure.test_industry -v
python3 -B -m studies.fit.disclosure.industry "$scratch/releases" "$scratch/volumes" \
    "$scratch/early" "$scratch/industry" "$scratch/industry-results" --capture
```

The 141 dated industry series and request receipts stay in the private cache. The archive release member identifies the original publication. The archive itself can update later, so subsequent corrections to historical entries may escape detection. Inspect `leads.csv` for dated rates, predictions and results, `summary.csv` for errors by target age group, `signed.csv` for matched release means and `cohort.csv` for the two selected publications. Adapted from Statistics Canada under its [Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence).
