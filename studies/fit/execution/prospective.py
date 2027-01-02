"""One prospective Canadian revision test, with a disjoint historical rehearsal."""
import argparse
from datetime import date, datetime, timezone
from fcntl import LOCK_EX, flock
from hashlib import sha256
import inspect
import json
from pathlib import Path
import re
from shutil import copyfile, copytree
from statistics import mean
import subprocess
from tempfile import TemporaryDirectory

from evidence.ingest.metadata import WDS, coordinate, unique
from studies.fit.canada import panel
from studies.fit.disclosure import lead, watch
from studies.fit.labour import wds
from studies.fit.rolling import targets
from studies.fit.signals import acquire, live as stream, monitor
from studies.fit.yearahead.issue import parse

START, OPEN, CLOSE = date(2027, 9, 30), date(2027, 11, 9), date(2027, 11, 30)
CALENDAR = "https://www.statcan.gc.ca/o1/en/the-daily/upcoming-releases"
DAILY = "https://www150.statcan.gc.ca/n1/daily-quotidien/271109/dq271109{}-eng.htm"


def now():
    return datetime.now(timezone.utc)


def local(stamp):
    if stamp.utcoffset() is None:
        raise ValueError("missing time zone")
    return stamp.astimezone(acquire.TORONTO).date()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def hashes(folder):
    return {str(p.relative_to(folder)): digest(p) for p in sorted(folder.rglob("*"))
            if p.is_file() and p not in (folder / "record.json", folder / "record.sha256")}


def read(folder):
    if digest(folder / "record.json") != (folder / "record.sha256").read_text().strip():
        raise ValueError(f"changed receipt in {folder.name}")
    raw = parse((folder / "record.json").read_bytes())
    if datetime.fromisoformat(raw["recorded_utc"]) > now():
        raise ValueError("clock precedes saved receipt")
    if raw["files"] != hashes(folder):
        raise ValueError(f"changed evidence in {folder.name}")
    return raw


def publish(stage, dest, status, **data):
    files = hashes(stage)
    stamp = now()
    if status == "issued" and (not OPEN <= local(stamp) < CLOSE or
                               data["estimate"]["as_of"] != local(stamp).isoformat()):
        raise ValueError("forecast window closed during collection")
    record = dict(status=status, recorded_utc=stamp.isoformat(), files=files, **data)
    monitor._append(stage / "record.json", record)
    (stage / "record.sha256").write_text(digest(stage / "record.json") + "\n")
    if dest.exists():
        raise ValueError("record already exists")
    if status == "issued" and local(now()) != local(stamp):
        raise ValueError("date changed before publication")
    stage.rename(dest)
    return record


def summary(folder):
    return {**read(folder), "sha256": digest(folder / "record.json")}


def check_times(folder):
    receipts = parse((folder / "capture.json").read_bytes())
    for name, receipt in receipts.items():
        retrieved = datetime.fromisoformat(receipt["retrieved_utc"])
        if retrieved > now():
            raise ValueError("future retrieval")
        rows = wds._objects((folder / f"{name}.json").read_bytes())
        for row in rows:
            for item in row.get("vectorDataPoint", [row]):
                if "releaseTime" in item and stream._publication_utc(item["releaseTime"]) > retrieved:
                    raise ValueError("future publication relative to retrieval")


def september(root, stage):
    records = [(p, r) for p, r in monitor._read(root / "calls")
               if r["forecast"] and r["snapshot"]["issue"] == "2027Q3"]
    if not records:
        return None
    # The archive is in issuance order. Later revisions cannot replace the original.
    path, row = records[0]
    observed = datetime.fromisoformat(row["observed_at"])
    if local(observed) >= OPEN:
        return None
    if (local(observed) < START or observed > now() or row["status"] != "issued" or
            row["timing"] != ("on_date" if local(observed) == START else "after_as_of")):
        raise ValueError("invalid first September call")
    for proof in sorted((root / "checks").glob("*.json")):
        check = parse(proof.read_bytes())
        if (check["mode"] != "fetch" or check["status"] != "issued"
                or Path(check["path"]).name != path.name or check["observed_at"] != row["observed_at"]):
            continue
        folder = root / "captures" / Path(check["capture"]).name
        archived = stage / "capture"
        copytree(folder, archived)
        key, clocks = stream._identity(archived)
        data = acquire.replay(archived)
        check_times(archived / "wds")
        times = [datetime.fromisoformat(t) for t in check["retrieved_utc"].values()]
        if (key != folder.name or clocks != check["retrieved_utc"]
                or check["issue"] != data["issue"]
                or not datetime.fromisoformat(check["started_at"]) <= min(times) <= observed
                <= datetime.fromisoformat(check["checked_at"]) <= now()
                or not all(START <= local(t) and t <= observed for t in times)
                or data != row["snapshot"] or data["issue"] != "2027Q3"
                or data["as_of"] != START.isoformat() or row["forecast"] != watch.issue.forecast(data)):
            raise ValueError("September capture does not match the original call")
        copyfile(path, stage / "call.json")
        copyfile(proof, stage / "check.json")
        return dict(observed_utc=observed.isoformat(), timing=row["timing"],
                    snapshot_sha256=digest(archived / "snapshot.json"))
    raise ValueError("missing original live fetch receipt")


def fetch(url):
    return subprocess.check_output(["curl", "-fsS", "--max-time", "35", "--max-filesize",
                                    "5000000", "--retry", "1", url])


def notice(stage):
    for suffix in "abcdef":
        url = DAILY.format(suffix)
        try:
            raw = fetch(url)
        except subprocess.CalledProcessError as exc:
            if exc.returncode == 22:  # Missing article or server error. Never infer a rate.
                continue
            raise
        page = raw.decode()
        if "Provincial and territorial economic accounts" in page:
            lead.extract(page, OPEN.isoformat())
            (stage / "notice.htm").write_bytes(raw)
            return url, page
    raise ValueError("no verified November 9 provincial notice, inspect The Daily")


def still_open(stage):
    raw = fetch(CALENDAR)
    rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", raw.decode(), re.I | re.S)
    labels = [" ".join(re.sub("<[^>]+>", " ", r).split()) for r in rows]
    title = "Gross domestic product, income and expenditure - third quarter 2027"
    if [r for r in labels if title in r] != [f"{CLOSE} {title}"]:
        raise ValueError("national schedule missing or changed, verify before issuing")
    (stage / "calendar.htm").write_bytes(raw)
    requests = {"current": (WDS+"getCubeMetadata", [{"productId": 36100104}])}
    cube = wds.capture(stage / "availability", requests,
                       lambda get: unique(get("current"), lambda c: int(c["productId"]) == 36100104))
    if not cube.get("releaseTime"):
        raise ValueError("missing current publication timestamp")
    check_times(stage / "availability")
    last = date.fromisoformat(cube["cubeEndDate"])
    if last < date(2027, 4, 1):
        raise ValueError("stale current national accounts")
    return last < date(2027, 7, 1)


def released(folder, day, replay=False):
    """Resolve the first Q3 archive member, including both ends of every growth rate."""
    requests = {"cubes": (WDS+"getCubeMetadata", [dict(productId=panel.VINTAGE)])}

    def read_data(get):
        cubes = get("cubes")
        cube = unique(cubes, lambda c: int(c["productId"]) == panel.VINTAGE)
        quarter_end = date(day.year, 9, 30)
        members = unique(cube["dimension"], lambda d: d["dimensionPositionId"] == 5)["member"]
        dates = [datetime.strptime(m["memberNameEn"], "%B %d, %Y").date() for m in members]
        available = [d for d in dates if d > quarter_end]
        if not available:
            return None
        if min(available) != day or day > local(now()):
            raise ValueError("first national edition differs from the locked date or is in the future")
        _, member, _ = acquire._vintage(cube, day, quarter_end)
        specs = {}
        for k in acquire.REAL:
            mid, label = targets.MEMBERS[k]
            specs[k] = panel.Spec(panel.VINTAGE, (1, 1, 1, mid, member),
                                  ("Canada", "Chained (2017) dollars", panel.ANNUAL, label,
                                   panel.english_date(day.isoformat())))
        requests["metadata"] = (WDS+"getSeriesInfoFromCubePidCoord", [
            dict(productId=s.table, coordinate=coordinate(s.members)) for s in specs.values()])
        ids = acquire._vectors(cubes, specs, get("metadata"))
        periods = panel.periods(count=(day.year-1997)*4+3)
        requests["volumes"] = acquire._slice([ids[k] for k in acquire.REAL], periods[-1])
        rows = get("volumes")
        levels, _ = acquire._series(rows, specs["Y"], ids["Y"], periods)
        return {targets.quarter(i): float(levels[p]) for i, p in enumerate(periods)}

    if replay:
        return wds.replay(folder, requests, read_data, require_timezone=True)
    levels = wds.capture(folder, requests, read_data)
    check_times(folder)
    return levels


def score(estimate, levels):
    year = date.fromisoformat(estimate["publication"]).year - 1
    rows = []
    for q in range(1, 5):
        key, base = f"{year}Q{q}", f"{year-1}Q{q}"
        calls = estimate["prior_year"][key]
        actual = 100 * (levels[key] / levels[base] - 1)
        errors = {k+"_error_pp": abs(actual-calls[k]) for k in ("previous", "projected")}
        rows.append(dict(quarter=key, level=levels[key], base_level=levels[base],
                         actual=actual, **calls, **errors))
    return dict(quarters=rows, **{k+"_mae_pp": mean(r[k+"_error_pp"] for r in rows)
                                  for k in ("previous", "projected")})


def rule():
    """Bind the tested functions and dates to the pre-notice registration."""
    functions = (lead.extract, lead.annual, watch.advance, watch.vintages.growth, score)
    return dict(issue="2027Q3", opens=str(OPEN), closes_exclusive=str(CLOSE),
                table=panel.VINTAGE, metric="mean absolute error in pp, 2026Q1 to Q4",
                code={f.__name__: sha256(inspect.getsource(f).encode()).hexdigest()
                      for f in functions})


def advance(root, out, stage):
    today = local(now())
    protocol = out / "protocol"
    if (out / "missed").exists():
        return summary(out / "missed")
    if not protocol.exists():
        if today >= OPEN:
            if (out / "forecast").exists():
                raise ValueError("missing original registration")
            publish(stage, out / "missed", "missed", reason="no pre-notice registration")
            return summary(out / "missed")
        publish(stage, protocol, "registered", rule=rule())
        stage.mkdir()
    locked = summary(protocol)
    if locked["rule"] != rule() or local(datetime.fromisoformat(locked["recorded_utc"])) >= OPEN:
        raise ValueError("registered rule changed or late")
    baseline, forecast, result, missed = (out / n for n in ("baseline", "forecast", "score", "missed"))
    if result.exists() and not forecast.exists():
        raise ValueError("missing original forecast")
    if not forecast.exists() and today >= CLOSE:
        publish(stage, missed, "missed", reason="closed without a prospective entry")
        return summary(missed)
    if forecast.exists() and not baseline.exists():
        raise ValueError("incomplete archive")
    if not baseline.exists():
        if today < START:
            return dict(status="pending", awaiting="2027Q3 September snapshot", protocol_sha256=locked["sha256"],
                        registered_utc=locked["recorded_utc"], opens=str(OPEN),
                        expires=str(CLOSE))
        evidence = september(root, stage)
        if evidence is None:
            return dict(status="pending", awaiting="original 2027Q3 live capture before November 9",
                        check_live_path=today >= OPEN)
        publish(stage, baseline, "pending", awaiting="provincial notice", protocol_sha256=locked["sha256"],
                **evidence)
        # publish moved the staged files. Its temporary parent still exists.
        stage.mkdir()
    base = summary(baseline)
    if base["protocol_sha256"] != locked["sha256"]:
        raise ValueError("changed registration")
    if not forecast.exists():
        if today < OPEN:
            return base
        url, page = notice(stage)
        if not still_open(stage):
            publish(stage, missed, "missed", reason="national GDP already available")
            return summary(missed)
        snapshot = acquire.replay(baseline / "capture")
        estimate = watch.advance(snapshot, page, OPEN, local(now()), CLOSE)
        publish(stage, forecast, "issued", baseline_sha256=base["sha256"], estimate=estimate,
                notice_url=url, calendar_url=CALENDAR)
    call = summary(forecast)
    if (call["baseline_sha256"] != base["sha256"] or
            not OPEN <= local(datetime.fromisoformat(call["recorded_utc"])) < CLOSE):
        raise ValueError("invalid forecast receipt")
    if result.exists():
        saved = summary(result)
        if saved["forecast_sha256"] != call["sha256"]:
            raise ValueError("forecast changed after scoring")
        return saved
    if today < CLOSE:
        return call
    levels = released(stage / "national", CLOSE)
    if levels is None:
        return dict(call, awaiting="national release member", expired=True)
    publish(stage, result, "scored", forecast_sha256=call["sha256"], release=str(CLOSE),
            **score(call["estimate"], levels))
    return summary(result)


def poll(live, out):
    wds.outside_repository(out)
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (out / ".lock").open("a") as lock, TemporaryDirectory(dir=out) as tmp:
        flock(lock, LOCK_EX)
        stage = Path(tmp) / "new"
        stage.mkdir()
        return advance(live, out, stage)


def rehearse(volumes, provincial, out):
    wds.outside_repository(out)
    folder = out / "rehearsal-2025"
    if folder.exists():
        return summary(folder)
    old = acquire.replay_volumes(volumes / "2025Q3")
    day, close = date(2025, 11, 6), date(2025, 11, 28)
    source = provincial / "2025.htm"
    receipt = unique(parse((provincial / "receipts.json").read_bytes()),
                     lambda r: r["url"].endswith("/251106/dq251106a-eng.htm"))
    if receipt["sha256"] != digest(source):
        raise ValueError("changed historical notice")
    estimate = watch.advance(old, source.read_text(), day, day, close)
    levels = released(volumes / "2025Q4" / "wds", close, replay=True)
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        stage = Path(tmp) / "new"
        stage.mkdir()
        publish(stage, folder, "rehearsal", estimate=estimate, notice=receipt,
                snapshot_sha256=digest(volumes / "2025Q3/snapshot.json"),
                national_sha256=digest(volumes / "2025Q4/wds/capture.json"),
                **score(estimate, levels))
    return summary(folder)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    for fn, flags in ((poll, ("live", "out")), (rehearse, ("volumes", "provincial", "out"))):
        part = sub.add_parser(fn.__name__)
        part.set_defaults(fn=fn)
        for flag in flags:
            part.add_argument("--"+flag, type=Path, required=True)
    args = vars(parser.parse_args())
    print(json.dumps(args.pop("fn")(**args), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
