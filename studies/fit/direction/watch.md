# Canadian monthly release watch

Call `watch.refresh(root)` with the private run directory. Read `watch/report.json` there or call `watch.refresh(root, offline=True)` for a local check. No scheduling or forecast changes occur in this module.

One [Statistics Canada metadata request](https://www.statcan.gc.ca/en/developers/wds/user-guide) checks products 14100287, 16100047 and 23100216 together on the first run after 08:30 Toronto time each day. Failed checks become eligible again after three hours. Only a new reference period triggers bulletin discovery. The collector checks the issue letters in order and requires an exact title, month, issue date and the linked table where applicable. A missing issue letter, format change or correction that changes the release date can require manual review. An error flags retained observations as stale. So does a release over 45 days old or a check over 36 hours old.

Each accepted month has its own directory containing the raw metadata, bulletin, any linked table and an edition file with retrieval time and SHA-256 hashes. A later check leaves that directory intact. This records the first version observed here. It cannot detect edits already made before retrieval, reconstruct missed months during downtime or establish when an observation first became tradable. Same-period revisions never overwrite the archive. No prior score uses the new files.

The December 2026 checks matched the two existing series for every displayed field.

* [November employment](https://www150.statcan.gc.ca/n1/daily-quotidien/261204/dq261204a-eng.htm) rose 23.9 thousand to 21,124.0 thousand. Unemployment fell 0.3 percentage points to 6.4%. Both series are seasonally adjusted.
* [October manufacturing](https://www150.statcan.gc.ca/n1/daily-quotidien/261214/dq261214b-eng.htm) new orders fell 1.1% from September. Statistics Canada flags the preliminary level for caution. Unfilled orders rose 0.1%. Changes use seasonally adjusted current dollars.
* [October rail freight](https://www150.statcan.gc.ca/n1/daily-quotidien/261222/dq261222c-eng.htm) rose 2.7% in tonnes from a year earlier.

Run `python -m unittest studies.fit.direction.test_watch` for synthetic release, failure, integrity and cache checks.
