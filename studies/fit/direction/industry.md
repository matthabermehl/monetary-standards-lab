# Did freight or orders improve Canadian contraction warnings?

**Rail freight improved probability accuracy after the first month of GDP, but gave no extra correct warnings.** The GDP bridge and rail adjustment each caught five of eight contractions at the one-third warning threshold. Rail added one false alarm. [July 2025 freight](https://www150.statcan.gc.ca/n1/daily-quotidien/250924/dq250924f-eng.htm) fell 0.4% year over year. On September 26 that signal raised the Q3 probability from 28.6% to 38.6%, and the first GDP estimate showed growth. Conversely, [January 2026 freight](https://www150.statcan.gc.ca/n1/daily-quotidien/260325/dq260325d-eng.htm) fell 4.2%. The March 31 adjustment from 15.9% to 25.9% still missed the Q1 contraction.

## Same dates and first GDP estimates

Each row compares the same 39 quarters from 2017 Q1 to 2026 Q3. Smaller contraction Brier scores are better. The middle row is primary. The other two revisit the same outcomes at different issue dates.

| Monthly GDP observations in quarter | GDP bridge | New orders | Rail | Both | Unfilled orders alone |
|---|---:|---:|---:|---:|---:|
| 0 | .1450 | .1639 | .1496 | .1507 | .1480 |
| 1 | .1197 | .1178 | .1075 | .1135 | .1139 |
| 2 | .1199 | .1240 | .1218 | .1211 | .1201 |

With one month observed, mean contraction probabilities were 16.2% for GDP alone and 17.8% with rail, against 20.5% observed. The rail Brier gain of .0123 has a paired 90% range of −.0015 to +.0267. Omitting 2020 and 2021 leaves 31 quarters and five contractions. Rail scored .0731 against .0877, a gain of .0146 with range +.0007 to +.0287. Both caught four contractions and rail still added one false alarm. Ranges use 1,000 circular four-quarter block resamples of paired score differences in sample order, joining across the omission. They do not adjust for multiple comparisons.

New orders alone caught four contractions with four false alarms at the primary date, versus five and two for GDP. Combining orders and freight gave five and three, with a Brier gain range of −.0045 to +.0176. Keep these as diagnostics. The apparent rail gain depends on issue timing and rests on few events.

## What was available

Follow each Statistics Canada Daily series through its previous-release links from October 2026 back to January 2015, yielding 142 dates per series. The [manufacturing table](https://www150.statcan.gc.ca/n1/daily-quotidien/261214/t001b-eng.htm) gives seasonally adjusted current-dollar changes against the prior month as revised *in that issue*. Check the printed monthly changes against both levels. New orders are [derived from sales and the change in backlog](https://www150.statcan.gc.ca/n1/daily-quotidien/261214/dq261214b-eng.htm). The new-order level carries a use-with-caution flag in 62 issues. Keep those flags. Unfilled orders are a separate sensitivity to avoid counting the backlog twice.

Use the [railway total tonnage headline](https://www150.statcan.gc.ca/n1/daily-quotidien/261222/dq261222c-eng.htm), year over year because freight is unadjusted. In [early releases](https://www150.statcan.gc.ca/n1/daily-quotidien/150325/dq150325d-eng.htm) the opening sentence gives the equivalent change. These are retrospective captures of dated issues. Undocumented edits remain possible. No current historical series supplies a missing value.

At each [bridge](../pulse/conditional.md) cutoff take the latest publication no more than 45 days old, inclusive. Add ten probability points for a decline and subtract ten otherwise, clipping to 0–100%. For the joint test average the two shifts before clipping. Apply no fitting. Require each target's GDP release to follow the cutoff and agree with the first-estimate sign and date in the [activity record](../pulse/regime.md). October 2026 new orders fell 1.1% while freight rose 2.7% year over year. Their opposite shifts cancel at December 23. The open quarter is unscored.

## Replay

From the checkout, supply the prior pulse output folder and a private destination outside the repository. First capture follows the dated links. Omit `--capture` for offline replay. Each series record includes its source URL.

```sh
python -m studies.fit.direction.industry "$GDP_PULSE" "$dest/industry" --capture
python -m unittest studies.fit.direction.test_industry
```
