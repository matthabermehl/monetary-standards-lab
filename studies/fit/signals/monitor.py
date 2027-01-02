"""Archive a dated core forecast or inspect the latest call and review deadlines."""
import argparse
from datetime import date, datetime, timezone
from fcntl import LOCK_EX, flock
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

from studies.fit.labour.wds import outside_repository
from studies.fit.rolling.bank import period, quarter_end
from studies.fit.yearahead import issue, regimes

OTTAWA = ZoneInfo("America/Toronto")


def _now():
    return datetime.now(timezone.utc)


def _calendar(today):
    # Start in the preceding quarter so today's deadline remains visible all day.
    previous = quarter_end(period(4 * today.year + (today.month - 1) // 3 - 1))
    result = {}
    for check in regimes._checks(previous):
        dates = check["review_by"]
        cadence = {12: "monthly", 4: "quarterly", 1: "annual"}[len(dates)]
        due = next(d for d in dates if d >= today.isoformat())
        group = result.setdefault(cadence, dict(review_by=due, events=[]))
        group["events"].append(check["event"])
    return result


def _read(folder):
    if folder.exists() and not folder.is_dir():
        raise ValueError("archive must be a directory")
    rows = []
    for index, path in enumerate(sorted(folder.glob("call-*.json")), 1):
        if path.name != f"call-{index:08}.json":
            raise ValueError("unexpected archive sequence, inspect before continuing")
        row = issue.parse(path.read_text(encoding="utf-8"))
        rows.append((path, row))
    return rows


def _summary(rows, now):
    today = now.astimezone(OTTAWA).date()
    result = dict(status="empty", checked_at=now.isoformat(), records=len(rows),
                  checks=_calendar(today))
    if rows:
        path, row = rows[-1]
        result["path"] = str(path)
        result.update({k: row[k] for k in ("observed_at", "status", "timing", "changes")})
        result.update({k: row["snapshot"][k] for k in ("issue", "as_of", "release")})
        result["latest_call"] = next((str(p) for p, r in reversed(rows) if r["forecast"]), None)
        if row["status"] == "pending":
            result["ready_to_issue"] = today.isoformat() >= result["as_of"]
        else:
            forecast = row["forecast"]
            result.update(target=forecast["target"], point=forecast["point"],
                          investment=forecast["watch"]["state"],
                          inflation=forecast["watch"]["inflation_watch"], scope=forecast["scope"])
    return result


def status(archive):
    """Read the latest record without issuing a forecast or recording a check."""
    return _summary(_read(Path(archive).resolve()), _now())


def _changes(previous, snapshot, forecast):
    if not previous:
        return {}
    old = previous["snapshot"]
    history, prior = snapshot["history"], old["history"]
    revisions = {}
    for q in history.keys() & prior.keys():
        for key, value in history[q].items():
            if value != prior[q][key]:
                revisions[key] = revisions.get(key, 0) + 1
    changes = dict(previous_issue=old["issue"], previous_release=old["release"],
                   source_changed=old["source"] != snapshot["source"],
                   revised_levels=revisions, added_quarters=sorted(history.keys() - prior.keys()))
    if forecast:
        before = previous["forecast"]
        changes.update(
            comparison="same_target" if forecast["target"] == before["target"] else "different_target",
            point_delta_pp={k: value - before["point"][k] for k, value in forecast["point"].items()},
            previous_investment=before["watch"]["state"],
            previous_inflation=before["watch"]["inflation_watch"],
        )
    return changes


def _append(path, row):
    # Never expose a partial JSON file, even to concurrent readers. link refuses replacement.
    with NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8") as tmp:
        json.dump(row, tmp, allow_nan=False, sort_keys=True, indent=2)
        tmp.flush()
        os.fsync(tmp.fileno())
        os.link(tmp.name, path)


def record(snapshot, archive):
    """Observe a complete snapshot now. The supplied vintage cannot set this clock."""
    folder = Path(archive).resolve()
    outside_repository(folder)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (folder / ".lock").open("a") as lock:
        flock(lock, LOCK_EX)
        rows = _read(folder)
        now = _now()
        today = now.astimezone(OTTAWA).date().isoformat()
        release = snapshot.get("release") if isinstance(snapshot, dict) else None
        if isinstance(release, str) and date.fromisoformat(release).isoformat() > today:
            raise ValueError("future release, wait for publication")
        output = issue.forecast(snapshot)
        pending = today < snapshot["as_of"]
        if rows and now < datetime.fromisoformat(rows[-1][1]["observed_at"]):
            raise ValueError("clock precedes last observation")
        for path, row in reversed(rows):
            if row["snapshot"] == snapshot:
                if not pending and row["status"] == "pending" and path == rows[-1][0]:
                    break  # The latest staged input can become a call at quarter end.
                return dict(_summary(rows, now), status="unchanged", duplicate_of=str(path),
                            latest_status=rows[-1][1]["status"], changes={})
        if rows and snapshot["release"] < rows[-1][1]["snapshot"]["release"]:
            raise ValueError("older vintage, use a separate replay archive")
        previous = next(((p, r) for p, r in reversed(rows) if r["forecast"]), None)
        revision = previous and previous[1]["snapshot"]["issue"] == snapshot["issue"]
        if pending:
            output = None
            comparison = rows[-1] if rows else None
            state = "pending"
            timing = "before_as_of"
        else:
            comparison = previous
            state = "revised" if revision else "issued"
            timing = "on_date" if today == snapshot["as_of"] else "after_as_of"
        row = dict(
            status=state,
            observed_at=now.isoformat(),
            timing=timing,
            snapshot=snapshot,
            forecast=output,
            compared_with=comparison[0].name if comparison else None,
            changes=_changes(comparison[1] if comparison else None, snapshot, output),
        )
        path = folder / f"call-{len(rows)+1:08}.json"
        _append(path, row)
        return _summary([*rows, (path, row)], now)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("snapshot", nargs="?", type=Path, help="omit for read-only status")
    args = parser.parse_args()
    try:
        if args.snapshot:
            result = record(issue.parse(args.snapshot.read_text(encoding="utf-8")), args.archive)
        else:
            result = status(args.archive)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (ValueError, ArithmeticError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
