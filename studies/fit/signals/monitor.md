# Monitor the year-ahead forecast

Use one private archive per forecast stream. Keep test runs, historical replays and live calls separate. This command records the [fixed core forecast](../yearahead/issue.md) and its two watches. It does not fetch data, schedule itself, declare reviews complete or score outcomes.

## Record and inspect

From the checkout, with Python 3.11 or later, NumPy and a local macOS or Linux filesystem, set `scratch` to a directory outside the checkout. Supply a complete [five-field snapshot](../yearahead/issue.md). For a synthetic trial, use the example in that guide and a fresh test archive.

```sh
python3 -B -m studies.fit.signals.monitor "$scratch/test-archive" "$scratch/snapshot.json"
python3 -B -m studies.fit.signals.monitor "$scratch/test-archive"
python3 -B -m unittest studies.fit.signals.test_monitor -v
```

The first command returns the observation and any changes. The second reads status without writing. Python callers can use `monitor.record(snapshot, archive)` with a dictionary and `monitor.status(archive)`.

* **Timing.** `release` is the publication date for the complete vintage through the preceding quarter. `as_of` is the issue quarter end. The monitor stamps `observed_at` in UTC when processing the input. It compares civil dates in Ottawa. `checked_at` is the time of this command. Keep the original capture and publication evidence separately. The monitor cannot verify the source's availability or the publication hour.
* **Pending.** A complete vintage released before quarter end can be saved with a null forecast. When `ready_to_issue` becomes true, resubmit the latest verified snapshot. Reading status alone never issues a call. A future release, duplicate JSON key, incomplete history or nonfinite level fails without adding a record.
* **Issued or revised.** An issue's first forecast is `issued`. A different snapshot for that same issue is `revised`. `on_date` means observed on the issue day. `after_as_of` includes late runs and historical reconstructions. Neither a date on the input nor a later reconstruction establishes a prospective prediction. Preserve the original call for future scoring. A revision published after the cutoff belongs in a subsequent issue's history.
* **Unchanged.** Repeating a parsed snapshot, including its source and release, returns `duplicate_of` and the latest status without another record. A repeat of an old call never moves the current call back. Keep the source identifier stable across downloads. A previously unseen older vintage or a backward observation clock stops the update. Check the input and clock, or use a separate archive for a historical replay.

Each numbered JSON file contains the parsed input, full output when issued, observation time and comparison. Local writers serialize updates and publish complete files without replacing an existing path. Keep the files together and backed up. The archive cannot prevent edits or deletion outside this command. `path` identifies the most recent record, which can be pending. `latest_call` identifies the most recent forecast.

## Read the changes and deadlines

For a new call, `changes` counts revised levels by series over the shared history and lists new quarters. `point_delta_pp` subtracts the preceding call in percentage points. Compare the current investment and inflation flags to their previous values. A `different_target` comparison spans different forecast years. It cannot measure a revision to the same target or an observed growth change. Pending records compare only their inputs to the last record.

The [review calendar](../yearahead/regimes.md#when-to-check-again) lists the next month end, quarter end and December 31, including today when due. These are review deadlines. Act on releases as they occur. The saved forecast separately retains the original year's deadlines.

| Frequency | Review |
|---|---|
| Monthly and on announcement | Inflation, rates and guidance, fiscal commitments, factory sales and orders, energy exports and machinery imports |
| Quarterly | Provincial plans and estimates, new national accounts vintage, investment stress and complete quarterly CPI |
| Annually and on benchmark revision | Definitions, reference prices and changes in previously published levels |

The historical proxy ranges have unverified coverage. Forecasts after 2019Q3 are outside the development window.
