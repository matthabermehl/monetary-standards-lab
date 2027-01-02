# Estimate statistical revisions separately from growth

The [existing forecast](../yearahead/issue.md) still predicts annual growth from q to q+4. The [new command](watch.py) runs the same calculation on the same input and adds a separate estimate of how much previously reported GDP growth may change. Its output is a new record. Keep the original call for scoring. The historical error bands still describe the earlier forecast only.

## Quarter end

From the repository root, use a full [quarterly snapshot](../signals/live.md) from a successful capture. Preserve the time of the original observation and the execution time of any later reconstruction separately.

```sh
python3 -B -m studies.fit.disclosure.watch "$capture/snapshot.json"
```

The latest observed quarter is q−1. The next edition will cover q. For the September issue, use the historical magnitude of revisions at Q3 releases. For other issues use the other three releases as a group. The statistic is the mean absolute change in the prior 12 quarterly year-over-year growth rates, in percentage points. It is neither an adjustment to the point estimate nor an error bar around it. The historical count at or above 0.25 points gives context only. At the December 2026 issue the average was 0.021 points over 42 comparable releases, with zero events reaching the threshold. The annual group averaged 0.229 over 14 releases with five reaching it.

[Revision history](revision-history.csv) contains the GDP subset of [the historical calculation](vintages.md), keeping the publication date, latest prior target, mean absolute revision and threshold flag from events.csv. It is fixed through November 2026. Only editions available by the snapshot's release enter a calculation. An older simulation uses a shorter history. The historical research design remains retrospective.

## Between the provincial and national releases

After the provincial and territorial accounts appear, read the Canada growth figure from that edition of *The Daily*. Use the September snapshot and independently verify the next national date against the [current Statistics Canada calendar](https://www.statcan.gc.ca/o1/en/the-daily/upcoming-releases). The following example replays an old observation with the [November 6, 2025 notice](https://www150.statcan.gc.ca/n1/daily-quotidien/251106/dq251106a-eng.htm).

```sh
python3 -B -m studies.fit.disclosure.watch "$september/snapshot.json" \
  --notice "$scratch/provincial/2025.htm" --publication 2025-11-06 \
  --as-of 2025-11-06 --next-release 2025-11-28
```

Verify the notice date, year, source and coverage. The [transfer rule](lead.md) compares the headline with the previous national estimate rounded to one decimal. Add that difference to each of the prior calendar year's four previously published year-over-year rates. Leave all other targets alone. Revisions can differ by quarter. The national headline and later accounts share inputs. The procedure has only seven later annual comparisons, with no declining annual benchmark revisions. It rejects pre-2020 cases, future notices, expired estimates and conflicting known national release dates. New schedules require external verification. If a notice cannot be identified, do not impute a change. When the Q3 accounts arrive, retire the estimate and compare all four projections with the new observations.

For 2027, the [published schedule](https://www.statcan.gc.ca/o1/en/the-daily/upcoming-releases) lists March 1, May 28, August 31 and November 30 for quarterly GDP. The [provincial release notice](https://www150.statcan.gc.ca/n1/daily-quotidien/261105/dq261105a-eng.htm) lists November 9. Check again before use. The command does not schedule its own execution.
