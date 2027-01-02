# Refresh the Canadian year-ahead call

From the checkout, choose a private directory outside it on a local macOS or Linux filesystem. Use Python 3.11 or later with NumPy, curl and Toronto time zone data. Run the same command for the first call and each subsequent check.

```sh
umask 077
python3 -B -m studies.fit.signals.live "$scratch/current"
```

Each check makes four bounded Statistics Canada requests for the [latest eligible vintage](acquire.md) and passes the complete snapshot to the [monitor](monitor.md). A quarter becomes eligible **on its last calendar day in Toronto**. For example, March 30 still selects the preceding December issue. March 31 selects the March issue, with history through December. Releases after March 31 belong to subsequent issues. Rechecking during April can detect corrections to the archived March vintage. It does not add April news to the March forecast.

Read standard output only on a successful exit. The JSON gives the issue, release, target, forecast, watches, changes and deadlines. Growth is annual percent change from issue to target. The consumption minus GDP gap is in percentage points. The original observation time remains visible even on an unchanged check. Use the first call for prospective scoring and retain revisions separately. A late reconstruction cannot establish a forecast on the original date. The historical ranges have unverified coverage.

* **Issued or revised** means the monitor saved a new call. A newly available eligible release can change the vintage even if all levels agree.
* **Unchanged** means the forecast input matches the latest call. The download still ran. Changes confined to raw metadata can produce a new capture without a new forecast.
* **Failure** exits nonzero. Check the error before retrying. A network interruption or incomplete release warrants another check after the source recovers. For missing CPI publication evidence, verify a [dated archive](prices.md) through the last required month and supply `--prices "$scratch/prices"`. For a changed fingerprint, older release or return to a superseded call, inspect the preserved evidence and the source. Never present a prior call as the result of a failed check.

For the same issue, the command rejects an older accounts edition or a backward move in a table or matching observation's publication time. It compares against the last successful check, including an unchanged one. A failed attempt keeps its verified input for inspection and leaves the last good call intact. Publication clocks cannot establish the order of two unseen corrections bearing identical timestamps.

Version comparisons use UTC instants. Explicit offsets and `Z` take precedence. A timestamp without an offset uses Toronto local time, including daylight saving. In the repeated hour when clocks fall back, an unmarked time is interpreted as the first occurrence. The second occurrence requires an explicit offset. The original source bytes retain their exact timestamps. The issue date and CPI eligibility still use the Toronto calendar.

The command serializes checks on one stream. It publishes `latest-check.json` with `checking` while running, then a completed result or `failed` on a handled refresh error. Check the timestamp and exit status. If the process cannot start or write, an earlier file can remain. Keep the directory together and treat the files as read-only.

| Directory | Contents |
|---|---|
| `checks/` | One receipt per completed attempt, with mode and retrieval times for verified captures |
| `captures/` | One replayable input per distinct set of requests, response bytes, monthly evidence and snapshot, excluding retrieval times |
| `calls/` | Numbered monitor records, including the full input and forecast |

The `capture` path in a receipt points to the first copy of those input bytes. Its original clocks stay intact. The receipt's `retrieved_utc` records the individual request times for this check. An offline replay retains the original clocks and reports `mode` as `replay`. Reading the monitor alone shows the last recorded call, even if a subsequent refresh failed.

## Reproduce an issue separately

Keep historical checks and offline trials in their own directories. Use a prepared CPI archive for the historical download. For offline replay, use a full capture from [acquire](acquire.md) or the `capture` path returned by a previous run.

```sh
python3 -B -m studies.fit.signals.live "$scratch/history" --issue 2019Q3 --prices "$scratch/prices"
python3 -B -m studies.fit.signals.live "$scratch/replay" --issue 2019Q3 --replay "$scratch/2019Q3"
python3 -B -m studies.fit.signals.monitor "$scratch/history/calls"
python3 -B -m unittest studies.fit.signals.test_live -v
```

For the 2019Q3 development case, two independent downloads matched the saved capture. The second returned unchanged. Ninety further offline checks in a separate replay stream retained one capture, one call and a receipt for each check. These checks exercise ingestion and storage. They do not test forecast accuracy. The command does not schedule itself, evaluate outcomes or complete the calendar's manual reviews.
