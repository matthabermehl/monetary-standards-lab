# Can a department’s spending history predict January–March dollars in December?

**For capital, the department’s own timing improved the estimate of October–December spending but made the January–March dollar forecast worse.** In 34 matched cases across 13 federal institutions, using own history instead of splitting the remaining authority evenly reduced October–December mean absolute error from $139 million to $114 million. January–March error rose from $157 million to $170 million. Only 10 of 34 forecasts improved. Keep the [annual allocation result](profiles.md) separate from this forecast.

## What was known in December?

Take the September financial report available before December 31. Subtract April–September spending from the authority reported in September. The even rule assigns half this balance to each remaining quarter. The timing rules estimate October–December spending as a fraction of that balance using earlier fiscal years. They assign the rest to January–March. Each rule assumes the department ultimately spends exactly its September authority. That assumption can fail in either direction.

Use the median fraction across all eligible prior observations for the same vote, either within the department or among other departments. Also retain the latest own fraction, a repeat of July–September spending and half of first-half spending. No current annual total or December quarter report enters these forecasts. The realized January–March amount equals annual voted expenditure less December cumulative spending. It includes signed accounting adjustments and cannot identify physical delivery or payment dates.

Mean absolute errors in millions of nominal Canadian dollars, equally weighted by vote-year, for fiscal years beginning 2022 through 2025.

| Vote | Cases | Repeat Q2 | First-half pace | Even | Other departments | Own median | Own latest |
|---|---:|---:|---:|---:|---:|---:|---:|
| Capital | 34 | 203.2 | 249.4 | 156.6 | 126.6 | 170.3 | 225.8 |
| Operating | 28 | 1,442.6 | 1,485.2 | 1,236.0 | 1,170.2 | 1,027.3 | 1,061.0 |
| Grants and contributions | 25 | 1,144.9 | 964.3 | 641.9 | 446.9 | 537.4 | 521.8 |

The capital result depends on scale. Median absolute error favoured even ($10.4 million) over own ($20.6 million) and peers ($36.5 million). Own beat even on mean error only in 2024. Excluding Defence, mean errors were $55.0 million even, $93.5 million own and $100.8 million peers. Removing only the 2025 Fisheries and Defence transfer cases gave $66.9 million even and $80.8 million own. Removing Fisheries across all years reversed the comparison ($135 million even and $127 million own).

Operating gains against even nearly disappeared when excluding Indigenous Services ($484 million even and $478 million own). Across all operating cases, own won only 14 of 28 against even and had higher median absolute error ($185 million versus $138 million). Grants improved against even in 19 of 25 cases, yet peers beat own on average. Four shared fiscal years, repeated institutions and changing coverage limit generalization.

## Why the ranking can reverse

January–March actual minus forecast equals annual expenditure minus September authority, plus forecast October–December spending minus actual October–December spending. The two errors can offset. The mean absolute annual gap alone was $272 million for capital.

For example, [Defence in September 2025](https://www.canada.ca/en/department-national-defence/corporate/reports-publications/quarterly-financial/september-30-2025.html) had $11.708 billion of capital authority and $4.507 billion used. The own rule forecast $3.260 billion for October–December and $3.941 billion for January–March. [December spending](https://www.canada.ca/en/department-national-defence/corporate/reports-publications/quarterly-financial/december-31-2025.html) for the quarter reached $5.194 billion. Annual expenditure exceeded September authority by $3.839 billion, leaving a January–March residual of $5.846 billion. Better evidence on changes to authority and on unused funds is needed before relying on timing alone.

## Evidence and reproduction

Use the [report archive](profiles.md) and its source keys. The replay requires each input page's modification date to follow quarter end and precede December 31 of the forecast year. This proxy cannot establish the exact page vintage. Use unique current-year columns. Earlier Q2 and Q3 reports must reconcile within $1,000 and have a positive Q2 balance. Keep signed fractions and restart organization 237 after its 2024 change. Of 119 matched outcomes, 19 lacked a qualifying Q2 input. Nine other timely inputs lacked matched outcomes. Of 100 remaining cases, 87 had both histories. Missing cases remain unknown.

## Does allowing for unused or additional authority help?

**Yes for capital in a retrospective check.** For each earlier year, divide actual January–March expenditure by the September balance. Multiply today's September balance by the department’s historical median ratio. This allows a typical gap between September authority and annual expenditure as well as a typical spending pattern. The two effects cannot be separated by this ratio.

Use only fiscal starts at least two years earlier, with positive September balances and dates screened on all three quarterly reports. Annual values come from later extracts. The original annual vintages remain unverified. Compare on the same cases, in millions of dollars of mean absolute error.

| Vote | Cases | Repeat latest eligible Q4 | Prior median Q4 share × authority | Even | Own timing | Peer timing | Peer Q4 / balance | Own Q4 / balance |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Capital | 31 | 189.4 | 122.9 | 169.4 | 174.7 | 126.8 | 208.0 | 86.0 |
| Operating | 24 | 1,824.6 | 1,067.2 | 990.5 | 717.2 | 866.2 | 793.6 | 1,020.2 |
| Grants and contributions | 22 | 708.5 | 473.6 | 644.3 | 607.0 | 498.1 | 457.6 | 1,060.6 |

For capital the own ratio beat even on mean error in each of four years. Excluding the 2025 transfer pair it scored $28.7 million versus $71.3 million even. Excluding Defence entirely, it still beat even ($53.1 million versus $58.3 million), but repeating the latest eligible Q4 did better ($49.7 million). Verify the old annual vintages and test future releases before adopting this capital rule. Operating and grants both lost to even using the own ratio.

Run from the repository root with the existing profiles archive and a separate output directory. The output includes the input digest, forecasts, source references, missing cases, signed gaps, year-specific scores and institution exclusions.

```sh
python3 -B -m studies.fit.execution.closing "$archive/profiles.json" "$out"
PROFILE_ARCHIVE="$archive" python3 -B -m unittest studies.fit.execution.test_closing
```
