# Did closing the federal books flag a revision?

**No directional advantage over always expecting an increase.** Federal operating expenses including net actuarial losses exceeded the March estimate at year-end in all five timely comparisons in 2020–26. Real government consumption growth rose on average in just two of those five revisions. Real GDP growth rose in all five. An unconditional upward call gives exactly the same results for both series.

[Statistics Canada's revision schedule](https://www150.statcan.gc.ca/n1/pub/13-605-x/2025001/article/00004-eng.htm) gives a reason to check. Table A1 traces government consumption from preliminary or modelled government finance statistics through updates from late filers, public accounts and local governments. The federal report offers a public view of one part of that process. The schedule gives no dollar attribution to that report.

## What was public before the third-quarter accounts?

Take the federal fiscal year ending in March of each release year. Read the preliminary April–March total in the March *Fiscal Monitor*. Subtract it from the same year's audited total in the *Annual Financial Report* only when that report appeared strictly between the Q2 and Q3 accounts. This measures the change in the current year's total. Comparing the reports' published growth rates would also mix in changes to last year's denominator, some already public before Q2.

The first two dates link to the reports. Days are calendar days before Q3, with negative values for late reports. Amounts are **millions of current Canadian dollars**. The last two columns give **percentage points**, averaging the four signed changes to real year-over-year growth rates ending from the previous Q2 through March. For example, the 2025 row covers 2024 Q2 through 2025 Q1. G is general government final consumption and Y is GDP. These means differ from fiscal-year growth and from the [12-quarter screen for major revisions](vintages.md). Bold Q3 dates meet that screen.

| March issue public by | Annual report | Q3 release | Days | Preliminary operating expenses incl. losses | Timely change | G | Y |
|---|---|---|---:|---:|---:|---:|---:|
| [2020-05-29](https://www.canada.ca/en/department-finance/services/publications/fiscal-monitor/2020/03.html) | [2020-11-30](https://www.canada.ca/en/department-finance/services/publications/annual-financial-report/2020/report.html) | **2020-12-01** | 1 | 100,807 | +4,993 | −0.078 | +0.320 |
| [2021-05-28](https://www.canada.ca/en/department-finance/services/publications/fiscal-monitor/2021/03.html) | [2021-12-14](https://www.canada.ca/en/department-finance/services/publications/annual-financial-report/2021/report.html) | 2021-11-30 | −14 | 117,440 | unavailable | +0.393 | +0.101 |
| [2022-05-27](https://www.canada.ca/en/department-finance/services/publications/fiscal-monitor/2022/03.html) | [2022-10-27](https://www.canada.ca/en/department-finance/services/publications/annual-financial-report/2022/report.html) | **2022-11-29** | 33 | 125,935 | +8,593 | +0.290 | +0.471 |
| [2023-05-26](https://www.canada.ca/en/department-finance/services/publications/fiscal-monitor/2023/03.html) | [2023-10-24](https://www.canada.ca/en/department-finance/services/publications/annual-financial-report/2023/report.html) | **2023-11-30** | 37 | 136,460 | +2,763 | +1.244 | +0.124 |
| [2024-05-31](https://www.canada.ca/en/department-finance/services/publications/fiscal-monitor/2024/03.html) | [2024-12-17](https://www.canada.ca/en/department-finance/services/publications/annual-financial-report/2024.html) | **2024-11-29** | −18 | 129,171 | unavailable | +0.596 | +0.244 |
| [2025-05-30](https://www.canada.ca/en/department-finance/services/publications/fiscal-monitor/2025/03.html) | [2025-11-07](https://www.canada.ca/en/department-finance/services/publications/annual-financial-report/2025.html) | **2025-11-28** | 21 | 130,215 | +4,259 | −0.125 | +0.599 |
| [2026-05-29](https://www.canada.ca/en/department-finance/services/publications/fiscal-monitor/2026/03.html) | [2026-11-06](https://www.canada.ca/en/department-finance/services/publications/annual-financial-report/2026.html) | 2026-11-30 | 24 | 141,249 | +3,432 | −0.097 | +0.027 |

Among the five major releases, the report arrived in time for four. The largest timely adjustment came in 2022, while the largest G revision came in 2023. The 2025 adjustment pointed up even as all four G growth rates fell. The positive 2026 adjustment accompanied a release below the major threshold.

## Timing and interpretation

[Finance Canada's catalogue](https://www.canada.ca/en/department-finance/services/publications.html) dates the 2021–26 issues. For 2020, the March report says May, [contemporaneous coverage](https://www.cjme.com/2020/05/29/statistics-canada-says-first-quarter-gdp-worst-showing-since-2009/) establishes availability by May 29 and the [November 30 announcement](https://www.canada.ca/en/department-finance/news/2020/11/government-of-canada-releases-supporting-canadians-and-fighting-covid-19-fall-economic-statement-2020.html) dates the annual release. The March 2020 issue warns that reporting extensions delayed accrual adjustments. Archived copies may reflect later corrections.

Only the 2022 and 2023 annual reports preceded the [provincial GDP disclosure](lead.md) among the major releases. Other documents could reveal information earlier. [Budget 2025](https://www.budget.canada.ca/2025/report-rapport/anx1-en.html) table A1.9 already showed $130.5 billion plus $4.0 billion on [November 4](https://www.canada.ca/en/department-finance/news/2025/11/government-of-canada-releases-budget-2025-canada-strong.html), two days before the provincial figures. [Preliminary government finance statistics](https://www150.statcan.gc.ca/n1/daily-quotidien/241122/dq241122b-eng.htm) were available November 22, 2024 under a different classification. Neither substitutes for an audited report in this comparison.

Use “Total other expenses” in the March expenses by object table and actual “Other expenses” in the annual statement of operations. Include net actuarial losses on both sides because March 2020 embedded them in expenses. The 2020 annual report's note 3 explains the split. Excluding them where separately reported still gives increases of $8,727m, $2,936m, $4,259m and $3,487m in 2022, 2023, 2025 and 2026. The federal totals include liability revaluations and provisions. Real consumption covers multiple levels of government and requires price and classification adjustments. These accounting records cannot identify which inputs Statistics Canada used, assign dollars to real growth, or establish an incremental forecast gain.

## Replay

Use the [vintage ledger](vintages.md) and a new folder outside the repository. Omit `--capture` for offline verification against saved receipts.

```sh
python3 -B -m studies.fit.disclosure.administrative /path/to/fiscal /path/to/ledger.csv --capture
python3 -B -m unittest studies.fit.disclosure.test_administrative
```
