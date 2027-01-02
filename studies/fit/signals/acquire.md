# Capture one Canadian quarter-end

The capture produces the five fields required by [the year-ahead forecast](../yearahead/issue.md). Choose an issue quarter *q* from 2015Q1 through the latest quarter end reached in Toronto. The history runs from 1997Q1 through *q* − 1. A timestamp with an offset uses its Toronto calendar date. An offset-free publisher timestamp is local time. The first observation after that history is deliberately unknown.

Use Python 3.11 or later with NumPy, curl and the Toronto time zone database. Choose a private directory outside the checkout. For this historical example, prepare the [dated CPI archive](prices.md#reproduction) in `$scratch/prices` first. The historical cross-check uses Poppler’s `pdftotext`.

```sh
umask 077
python3 -B -m studies.fit.signals.acquire capture 2019Q3 "$scratch/2019Q3" --prices "$scratch/prices"
python3 -B -m studies.fit.signals.acquire replay "$scratch/2019Q3" --prices "$scratch/prices"
python3 -B -m studies.fit.yearahead.issue "$scratch/2019Q3/snapshot.json"
python3 -B -m unittest studies.fit.signals.test_acquire -v
```

For a new quarter-end, substitute its quarter and an unused folder. Omit `--prices` to use WDS update dates alone. If any CPI update postdates the cutoff, the command stops. Check the [monthly releases](prices.md) and repeat with `--prices` once the archive covers every required month. The historical archive has a finite calendar. Extend it with dated evidence before relying on that cross-check for newer months. Keep each successful capture. Send the saved snapshot to the [monitor](monitor.md) to retain calls and compare revisions.

Python callers use `acquire.capture(issue, folder, prices=None)` and `acquire.replay(folder, prices=None)`. Both return the snapshot dictionary. The command prints it as JSON. For a separate study that supplies its own dated CPI, add `--volumes-only` to both commands or use `capture_volumes(issue, folder)` and `replay_volumes(folder)`. Those histories contain eight volume series and cannot be issued until CPI has been added.

## Publication evidence

* [National accounts, table 36-10-0431-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043101). Select the latest **Release** member after the end of *q* − 1 and by the end of *q*. Resolve every [real series](../yearahead/accounts.md#measurement) against that member. All volumes are millions of chained Canadian dollars at seasonally adjusted annual rates. Footnote 2 assigns 2007 prices through August 2018, 2012 prices from November 2018 through September 2023, then 2017 prices. Never splice histories with different bases. A missing or incomplete release stops the capture. The archive can be republished later, so its WDS update time can exceed the issue date. The dated release member establishes the vintage. Silent corrections to that member since publication can escape this check.
* [All-items CPI, table 18-10-0004-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000401). Vector 41690973 is Canada’s unadjusted monthly index, 2002 = 100. Statistics Canada [reports that these levels are unrevised](https://www23.statcan.gc.ca/imdb/p2SV.pl?Function=getSurvey&Id=1578806). WDS timestamps can still reflect later maintenance. With `--prices`, every monthly tenth of an index point must match the dated publication. Its availability date then replaces the WDS timestamp. The quarter takes the arithmetic mean of exactly three consecutive months. The snapshot release date is the later of the national accounts release and the last availability date across all CPI months.
* The [Web Data Service](https://www.statcan.gc.ca/en/developers/wds/user-guide) requests use explicit reference-period bounds. The last quarter and month use their first calendar day as the reference key. The capture checks vector identity, coordinates, units, reporting precision, status, dates, completeness, duplicates and positive levels. It validates the finished history through the forecast before publishing the folder.

## Historical volume checks

For the [frozen comparison](lock.md), use the volume-only capture and [dated monthly CPI](prices.md) separately. Each issue below saves its own release and request receipts. Run this from the checkout with a fresh private destination.

```sh
python3 -B - "$scratch/volumes" <<'PYTHON'
from pathlib import Path
import sys
from studies.fit.rolling.bank import quarters
from studies.fit.signals.acquire import capture_volumes, replay_volumes

for issue in quarters("2020Q1", "2026Q4"):
    folder = Path(sys.argv[1]) / issue
    snapshot = capture_volumes(issue, folder)
    assert replay_volumes(folder) == snapshot
PYTHON
```

All 28 issues had exactly one eligible release member each. The dates and member IDs agreed with the release calendar retrieved before the comparison. They ran from February 28, 2020 through November 30, 2026. All 2,954 quarterly rows across the 28 overlapping histories replayed successfully. Each bounded request ended at the quarter immediately before its issue. The row count includes repeated histories.

## Replay and verification

`wds/` holds the original responses and a request record with URLs, POST bodies, retrieval times in UTC and SHA-256 digests. `manifest.json` records the vectors, release, price base, CPI evidence type and fingerprints. Offline replay checks requests and response bytes, recomputes the snapshot and compares it with `snapshot.json`. It also checks `monthly_dates.json` for a full capture. A dated replay can reuse the saved monthly dates or supply the original `--prices` folder to verify all publications again. These checks detect local inconsistencies. Keep the original archives separately backed up.

The March 3, 2015 and August 30, 2019 captures reproduced all 1,458 quarterly values across the two earlier histories, with 486 monthly CPI observations checked against dated publications. The synthetic tests cover later releases, incomplete months, duplication, incorrect units, future dates, raw data changes and altered publication evidence. A historical reconstruction cannot establish that a forecast was made on the original date.

Adapted from Statistics Canada, national accounts and Consumer Price Index. This does not constitute an endorsement by Statistics Canada of this product. [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/terms-conditions/open-licence)
