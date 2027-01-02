# Can the Labour Force Survey warn of a negative first GDP print?

**No consistent gain.** Before the first monthly industry GDP release for the quarter, the labour adjustment reduced the contraction Brier score by 0.00110 across 39 quarters, with eight contractions. The paired 90% range for the difference runs from −0.00405 to +0.00230. Scoring only 2022 Q1 onward, the adjustment worsened the score at every stage. Keep the original [GDP bridge](../pulse/conditional.md) as the comparator.

| GDP months reported | Hours available | Bridge | Labour balance | Hours alone | Jobs alone | Unemployment alone | Bridge since 2022 | Balance since 2022 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 22/39 | .14500 | .14390 | .14514 | .14470 | .14470 | .19281 | .19446 |
| 1 | 21/39 | .11975 | .11822 | .12108 | .11748 | .11831 | .12421 | .12514 |
| 2 | 17/39 | .11993 | .12052 | .11994 | .12038 | .12192 | .14006 | .14045 |

Each row covers the same 2017 Q1–2026 Q3 targets at the close of that stage's issue date. Lower scores are better. Among the 22 early decisions with measured hours, including five contractions, hours alone scored .15658 against .15634 for the bridge. The balance scored .15692. Coverage varies with bulletin wording and vintage availability, so this subset can be selective.

At a contraction probability of at least one third, the early labour balance caught two of eight contractions with zero false alarms. The bridge caught one with zero false alarms. The additional warning was 2023 Q3, moving from 32.35% to 34.52% on September 1 with no numeric hours change available. Both methods caught five with two false alarms after one GDP month, then four with two false alarms after two months. The report records hits and false alarms for every method and sample under `alerts`.

## What was available

Follow the previous-release links from [November 2026](https://www150.statcan.gc.ca/n1/daily-quotidien/261204/dq261204a-eng.htm) through January 2015. For each of 143 issues, verify publication date, reference month and the linked seasonally adjusted Table 1. Read national employment in thousands, unemployment rate in percent and both published month-to-month changes from that issue. This keeps the comparison month on the same vintage even after a population or seasonal update. See the [January 2015 table](https://www150.statcan.gc.ca/n1/daily-quotidien/150206/t150206a001-eng.htm) and [November 2026 table](https://www150.statcan.gc.ca/n1/daily-quotidien/261204/t001a-eng.htm). Dated public pages may include corrections made after issue. The 2022 notices on racialized groups concern other breakdowns.

National total hours have 51 hand-read monthly changes in the original bulletins. Replay checks the magnitude and adjacent direction or explicit sign against the text. Identifying the national monthly comparison still requires editorial judgment. For example, [January 2024](https://www150.statcan.gc.ca/n1/daily-quotidien/240209/dq240209a-eng.htm) rose 0.6% monthly and 1.1% annually. [October 2025](https://www150.statcan.gc.ca/n1/daily-quotidien/251107/dq251107a-eng.htm) fell 0.2% monthly. Only an explicit unchanged reading counts as zero when no number is given. Annual comparisons, industry changes and qualitative approximations are excluded.

[Table 14-10-0289](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410028902) adds January–November 2026. Use national seasonally adjusted actual main-job hours vector 4391505 only when the current observation's release date matches the bulletin and its predecessor was available by then. Round the ratio change to one decimal percent. Earlier current observations carry later release timestamps, and [daily delta files](https://www.statcan.gc.ca/en/developers/df/user-guide) retain only five recent releases. Leave 81 months missing. The January 2, 2027 capture reconstructs availability from release timestamps. It cannot independently confirm the contents of a local snapshot taken on each 2026 issue date. Keep the original private snapshot because subsequent revisions can remove eligible timestamps and a rolling 144-month request moves forward.

## Same-date test

Use the most recent target-quarter survey released by each cutoff. Falling employment, rising unemployment rate and falling hours each score +1, opposite moves −1, ties zero. Average available signs. For a single-indicator test a missing sign leaves weights unchanged. Give each resolved earlier same-stage GDP forecast error weight 1 + 0.5 × current balance × historical balance. Apply each signed error to today's bridge estimate and take the weighted fraction strictly below zero. Verify the equal-weight result against every archived bridge probability and the outcome against the dated quarterly record. The rule was fixed before running this comparison, with the existing GDP results known. No coefficient was fitted. The [paired block range](../pulse/regime.md) is descriptive. Subsets change scoring only.

Run from the project root with the pulse archive and an external labour directory. Add `--capture` for an initial download. The offline command writes series.json and report.json.

```sh
python -B -m unittest studies.fit.direction.test_labour
python -B -m studies.fit.direction.labour "$GDP_PULSE" "$dest/labour"
```
