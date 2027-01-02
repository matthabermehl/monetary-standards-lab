"""Read-only economic and market context. Each feed retains its own observation dates."""
import argparse
from datetime import date, datetime, timedelta, timezone
from fcntl import LOCK_EX, flock
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from evidence.ingest.metadata import WDS
from studies.fit.labour.wds import outside_repository
from studies.fit.signals.acquire import TORONTO
from studies.fit.signals.live import _publication_utc

# Name, table, vector, dimensions, scale, title.
STAT = {
    "gdp": ("Real GDP by industry", 36100434, 65201210, "1.1.1.1", 6,
            "Canada;Seasonally adjusted at annual rates;Chained (2017) dollars;All industries"),
    "sales": ("Real manufacturing sales", 16100013, 123263908, "1.1.1", 6,
              "Canada;Sales of goods manufactured (shipments);Total, durable and non-durable goods"),
    "cpi": ("Consumer prices", 18100004, 41690973, "2.2", 0, "Canada;All-items"),
    "jobs": ("Unemployment rate", 14100287, 2062815, "1.7.1.1.1.1", 0,
             "Canada;Unemployment rate;Total - Gender;15 years and over;Estimate;Seasonally adjusted"),
}
BANK = {
    "fx": ("Canadian dollars per US dollar", "FXUSDCAD", "USD/CAD", "Canadian dollars per US dollar"),
    "policy": ("Overnight target", "V39079", "Target for the overnight rate (business daily)", "Percent"),
    "two": ("Two-year yield", "BD.CDN.2YR.DQ.YLD", "Benchmark bond yield, 2-year", "Percent"),
    "ten": ("Ten-year yield", "BD.CDN.10YR.DQ.YLD", "Benchmark bond yield, 10-year", "Percent"),
    "energy": ("Energy prices", "M.ENER", "Monthly BCPI Energy - v52673498", None),
}
VALET = "https://www.bankofcanada.ca/valet/observations/"
GROUPS = ("economy", "markets", "energy")


def requests(group):
    if group == "economy":
        meta, data = [], []
        for _, table, vector, coord, _, _ in STAT.values():
            meta.append(dict(productId=table, coordinate=coord + ".0" * (10-len(coord.split(".")))))
            data.append(dict(vectorId=vector, latestN=37))
        return {"series": (WDS + "getSeriesInfoFromCubePidCoord", meta),
                "levels": (WDS + "getDataFromVectorsAndLatestNPeriods", data)}
    keys = [v[1] for k, v in BANK.items() if (k == "energy") == (group == "energy")]
    n = 37 if group == "energy" else 270
    return {"prices": (VALET + ",".join(keys) + f"/json?recent={n}", None)}


def fetch(group):
    data = {}
    for name, (url, body) in requests(group).items():
        cmd = ["curl", "-fsS", "--retry", "2", "--max-time", "30", "--max-filesize", "5000000", url]
        if body is not None:
            cmd += ["-H", "Content-Type: application/json", "--data", json.dumps(body)]
        data[name] = subprocess.check_output(cmd, text=True)
    return data


def months(points, count):
    if len(points) != count:
        raise ValueError("incomplete history")
    previous = None
    for period, _ in points:
        d = date.fromisoformat(period)
        if d.day != 1 or previous and (d-timedelta(days=1)).replace(day=1) != previous:
            raise ValueError("discontinuous months")
        previous = d


def stat_rows(payload):
    result = {}
    for row in payload:
        obj = row["object"]
        if row["status"] != "SUCCESS" or obj["vectorId"] in result:
            raise ValueError("ambiguous statistical series")
        result[obj["vectorId"]] = obj
    return result


def economy(data, now):
    meta, levels = (stat_rows(json.loads(data[k])) for k in ("series", "levels"))
    result = {}
    for k, (name, table, vector, coord, scale, title) in STAT.items():
        m, values = meta[vector], levels[vector]
        for row in (m, values):
            if row["productId"] != table or row["coordinate"] != coord+".0"*(10-len(coord.split("."))):
                raise ValueError(f"wrong {k} selection")
        expected_unit = {"cpi": 17, "jobs": 239, "gdp": 81, "sales": 81}[k]
        if (m["SeriesTitleEn"] != title or m["terminated"] or m["scalarFactorCode"] != scale
                or m["frequencyCode"] != 6 or m["memberUomCode"] != expected_unit):
            raise ValueError(f"changed {k} definition")
        stamps, points = [], []
        for p in sorted(values["vectorDataPoint"], key=lambda x: x["refPer"]):
            stamp = _publication_utc(p["releaseTime"])
            d = date.fromisoformat(p["refPer"])
            if (stamp > now or stamp.astimezone(TORONTO).date().replace(day=1) <= d or
                    (p["frequencyCode"], p["scalarFactorCode"], p["symbolCode"], p["statusCode"],
                     p["securityLevelCode"]) != (6, scale, 0, 0, 0)):
                raise ValueError(f"check {k} timing or units")
            points.append([d.isoformat(), float(p["value"])])
            stamps.append(stamp.isoformat())
        months(points, 37)
        result[k] = dict(name=name, group="economy", points=points, release=stamps[-1],
                         updates=stamps, unit="%" if k == "jobs" else "index" if k == "cpi" else "million 2017 CAD",
                         source=f"https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid={table}01")
    return result


def prices(data, group, now):
    payload = json.loads(data["prices"])
    result = {}
    for k, (name, code, label, unit) in BANK.items():
        if (k == "energy") != (group == "energy"):
            continue
        m = payload["seriesDetail"][code]
        frequency = "monthly" if k == "energy" else "daily"
        if (m["label"], m["dateFormat"], m["metadata"].get("unit")) != (label, frequency, unit):
            raise ValueError(f"changed {k} series")
        points = sorted([p["d"], float(p[code]["v"])] for p in payload["observations"] if code in p)
        if k == "energy":
            months(points, 37)
        elif len(points) != 270 or any(date.fromisoformat(t).weekday() >= 5 for t, _ in points):
            raise ValueError(f"incomplete business-day series for {k}")
        if (len({t for t, _ in points}) != len(points) or
                any(date.fromisoformat(t) > now.astimezone(TORONTO).date() for t, _ in points)):
            raise ValueError("duplicate or future observation")
        result[k] = dict(name=name, group=group, points=points, release=None,
                         unit="%" if unit == "Percent" else "CAD per USD" if k == "fx" else "index",
                         source=VALET+code+"/json?recent=37")
    return result


def read(raw, group, when):
    result = economy(raw, when) if group == "economy" else prices(raw, group, when)
    for key, row in result.items():
        if any(not isfinite(v) or (key in ("fx", "energy", "cpi", "sales", "gdp") and v <= 0)
               for _, v in row["points"]):
            raise ValueError(f"invalid {key} level")
    return result


def progress(old, new):
    for key, row in old.items():
        if (row["points"][-1][0] > new[key]["points"][-1][0] or
                row["release"] and row["release"] > new[key]["release"]):
            raise ValueError(f"source regressed for {key}")
        if "updates" in row:
            earlier = dict(zip((p[0] for p in row["points"]), row["updates"], strict=True))
            for (t, _), stamp in zip(new[key]["points"], new[key]["updates"], strict=True):
                if stamp < earlier.get(t, ""):
                    raise ValueError(f"older update for {key}")


def encode(data):
    return json.dumps(data, sort_keys=True, allow_nan=False, ensure_ascii=False).encode()


def update(folder, group):
    """Publish a receipt only after validation. A failed check keeps the prior dated data."""
    home = folder / group
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    latest = home / "latest.json"
    previous = json.loads(latest.read_bytes()) if latest.exists() else dict(checked=None, edition=None)
    old, content = {}, None
    if previous["edition"]:
        content = (home / previous["edition"]).read_bytes()
        if sha256(content).hexdigest()+".json" != previous["edition"]:
            raise ValueError("archive integrity failure")
        record = json.loads(content)
        if encode(record["requests"]) != encode(requests(group)):
            raise ValueError("archive belongs to a different request")
        old = read(record["raw"], group, datetime.fromisoformat(previous["checked"]))
    with TemporaryDirectory(dir=home) as tmp:
        stage = Path(tmp) / "source"
        try:
            raw = fetch(group)
            now = datetime.now(timezone.utc)
            if previous["checked"] and now < datetime.fromisoformat(previous["checked"]):
                raise ValueError("local check time regressed")
            new = read(raw, group, now)
            progress(old, new)
            # Statistics Canada returns vectors in arbitrary order. Retain the
            # original source bytes until values or their publication clocks change.
            if old != new or content is None:
                content = encode(dict(requests=requests(group), raw=raw))
            name = sha256(content).hexdigest()+".json"
            path = home / name
            if path.exists():
                if path.read_bytes() != content:
                    raise ValueError("archive mismatch")
            else:
                stage.write_bytes(content)
                stage.replace(path)
            state = dict(checked=now.isoformat(), edition=name, error=None)
        except (ArithmeticError, AttributeError, ValueError, TypeError, IndexError, KeyError, OSError,
                subprocess.SubprocessError) as e:
            state = previous | dict(error=type(e).__name__)
            new = old
        state["attempted"] = datetime.now(timezone.utc).isoformat()
        if state["edition"] != previous["edition"] or state["error"] != previous.get("error"):
            history = home / "checks"
            history.mkdir(mode=0o700, exist_ok=True)
            with (history / (state["attempted"].replace(":", "")+".json")).open("xb") as f:
                f.write(encode(state))
        stage.write_bytes(encode(state))
        stage.replace(latest)
    return new, state


def check(root):
    outside_repository(root)
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    with (root / ".lock").open("a") as lock:
        flock(lock, LOCK_EX)
        groups, series = {}, {}
        for group in GROUPS:
            rows, groups[group] = update(root, group)
            series.update(rows)
        return dict(checked=datetime.now(timezone.utc).isoformat(), groups=groups, series=series)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    result = check(args.root)
    print(encode(result).decode())
    if any(g["error"] for g in result["groups"].values()):
        raise SystemExit(1)
