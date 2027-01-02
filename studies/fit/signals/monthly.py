"""Check Canadian monthly indicators separately from dated quarterly forecasts."""
import argparse
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from fcntl import LOCK_EX, flock
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from evidence.ingest.metadata import WDS, coordinate, unique
from studies.fit.canada.panel import Spec
from studies.fit.labour import wds
from studies.fit.yearahead.issue import parse
from .acquire import CPI, TORONTO, _vectors
from .live import _publication_utc


SPECS = {"cpi": CPI, "sales": Spec(16100013, (1, 1, 1), (
    "Canada", "Sales of goods manufactured (shipments)", "Total, durable and non-durable goods"),
    frequency=6, vector=123263908)}
TITLES = {"cpi": "Consumer Price Index, monthly, not seasonally adjusted",
          "sales": "Real manufacturing sales, orders, inventory owned and inventory to sales ratio, "
                   "2017 dollars, seasonally adjusted"}
POLICY_COUNT = 50
REQUESTS = {
    "cubes": (WDS + "getCubeMetadata", [dict(productId=s.table) for s in SPECS.values()]),
    "metadata": (WDS + "getSeriesInfoFromCubePidCoord", [
        dict(productId=s.table, coordinate=coordinate(s.members)) for s in SPECS.values()]),
    "values": (WDS + "getDataFromVectorsAndLatestNPeriods", [
        dict(vectorId=s.vector, latestN=13) for s in SPECS.values()]),
    "policy": (f"https://www.bankofcanada.ca/valet/observations/V39079/json?recent={POLICY_COUNT}", None),
}


def _now():
    return datetime.now(timezone.utc)


def _statcan(key, cubes, rows, clocks):
    spec = SPECS[key]
    cube = unique(cubes, lambda c: int(c["productId"]) == spec.table)
    edition = _publication_utc(cube["releaseTime"])
    if cube["cubeTitleEn"] != TITLES[key] or edition > clocks["cubes"]:
        raise ValueError(f"check {key} definition or publication time")
    data = unique(rows, lambda r: r["vectorId"] == spec.vector)
    if (data["productId"], data["coordinate"]) != (spec.table, coordinate(spec.members)):
        raise ValueError(f"wrong {key} series")
    points = sorted(data["vectorDataPoint"], key=lambda p: p["refPer"])
    if len(points) != 13:
        raise ValueError(f"incomplete {key} history")
    if cube.get("cubeEndDate") and cube["cubeEndDate"] != points[-1]["refPer"]:
        raise ValueError(f"{key} terminal month differs from table end date")
    levels, releases = [], {}
    previous = None
    decimals = int(key == "cpi")
    for p in points:
        d = date.fromisoformat(p["refPer"])
        if (d.day != 1 or p.get("refPerRaw", p["refPer"]) != p["refPer"]
                or previous and (d - timedelta(days=1)).replace(day=1) != previous):
            raise ValueError(f"nonconsecutive {key} months")
        previous = d
        stamp = _publication_utc(p["releaseTime"])
        if (stamp > min(edition, clocks["values"])
                or stamp.astimezone(TORONTO).date().replace(day=1) <= d):
            raise ValueError(f"invalid {key} release time")
        releases[d.isoformat()[:7]] = stamp.isoformat()
        if (p["frequencyCode"], p["scalarFactorCode"], p["statusCode"], p["securityLevelCode"],
                p["symbolCode"], p["decimals"]) != (6, spec.scale, 0, 0, 0, decimals):
            raise ValueError(f"unusable {key} status, precision or units")
        x = p["value"]
        if (type(x) not in (Decimal, int) or not Decimal(x).is_finite()
                or x <= 0 or round(x, decimals) != x):
            raise ValueError(f"invalid {key} level")
        levels.append(Decimal(x))

    def growth(base):
        return round(float(100 * (levels[-1] / base - 1)), 6)

    return dict(month=previous.isoformat()[:7], level=float(levels[-1]),
                unit="index 2002=100, NSA" if key == "cpi" else "million 2017 CAD, SA",
                yoy_pct=growth(levels[0]), mom_pct=growth(levels[-2]),
                release_utc=next(reversed(releases.values())), table_utc=edition.isoformat(),
                updates_utc=releases)


def _policy(payload, now):
    row = payload["seriesDetail"]["V39079"]
    if (row["label"], row["dateFormat"], row["metadata"]["unit"], row["metadata"]["frequency"]) != (
            "Target for the overnight rate (business daily)", "daily", "Percent", "Business daily"):
        raise ValueError("check V39079 definition or units")
    rates = {}
    for point in payload["observations"]:
        d = date.fromisoformat(point["d"])
        raw = point["V39079"]["v"]
        if not isinstance(raw, str) or point["d"] != d.isoformat() or d.weekday() >= 5:
            raise ValueError("invalid Valet business date or rate")
        rate = Decimal(raw)
        if d > now.astimezone(TORONTO).date() or d in rates or not rate.is_finite():
            raise ValueError("invalid or duplicate Valet observation")
        rates[d] = rate
    if len(rates) != POLICY_COUNT:
        raise ValueError(f"incomplete Valet coverage, expected {POLICY_COUNT} observations")
    # V39079 carries the target across weekdays, including holidays.
    days = sorted(rates)
    for a, b in zip(days, days[1:]):
        if (b - a).days != (3 if a.weekday() == 4 else 1):
            raise ValueError(f"incomplete Valet weekday coverage after {a}")
    last = days[-1]
    prior = max(d for d in days if d < last.replace(day=1))
    return dict(date=last.isoformat(), percent=float(rates[last]), prior_date=prior.isoformat(),
                prior_percent=float(rates[prior]), change_bp=float(100 * (rates[last] - rates[prior])))


def _read(folder, manifest):
    data, clocks = {}, {}
    for name, request in REQUESTS.items():
        raw = (folder / f"{name}.json").read_bytes()
        clocks[name] = datetime.fromisoformat(manifest[name]["retrieved_utc"])
        if manifest[name] != wds._identity(request, raw) | {"retrieved_utc": clocks[name].isoformat()}:
            raise ValueError(f"changed {name} capture")
        data[name] = parse(raw) if name == "policy" else wds._objects(raw)
    _vectors(data["cubes"], SPECS, data["metadata"])
    return {k: _statcan(k, data["cubes"], data["values"], clocks) for k in SPECS} | {
        "policy": _policy(data["policy"], clocks["policy"])}


def _digest(manifest):
    return sha256("".join(manifest[name]["sha256"] for name in REQUESTS).encode()).hexdigest()


def _save(root, folder, receipt):
    manifest = {}
    for name, (url, body) in REQUESTS.items():
        cmd = ["curl", "--fail", "--silent", "--show-error", "--retry", "2",
               "--max-time", "30", "--max-filesize", "5000000", url]
        if body is not None:
            cmd.extend(["--header", "Content-Type: application/json", "--data", json.dumps(body)])
        raw = subprocess.check_output(cmd)
        manifest[name] = wds._identity((url, body), raw) | {"retrieved_utc": _now().isoformat()}
        (folder / f"{name}.json").write_bytes(raw)
    result = _read(folder, manifest)
    receipt["retrieved_utc"] = {k: v["retrieved_utc"] for k, v in manifest.items()}
    digest = _digest(manifest)
    editions = root / "editions"
    editions.mkdir(mode=0o700, exist_ok=True)
    entries = sorted(editions.iterdir())
    if entries:
        last = entries[-1]
        prior = parse((last / "manifest.json").read_bytes())
        if last.name != f"{len(entries):08d}-{_digest(prior)}":
            raise ValueError("changed monthly edition identity or numbering")
        old = _read(last, prior)
        if old != parse((last / "summary.json").read_bytes()):
            raise ValueError("stored monthly summary changed")
        if (old["policy"]["date"] > result["policy"]["date"] or any(
                old[k]["month"] > result[k]["month"] or old[k]["table_utc"] > result[k]["table_utc"]
                or any(old[k]["updates_utc"].get(m, "") > t for m, t in result[k]["updates_utc"].items())
                for k in SPECS)):
            raise ValueError("older monthly source, verify publication")
        if last.name.endswith(digest):
            receipt.update(result, status="unchanged", edition=last.name)
            return
        if any(e.name.endswith(digest) for e in entries):
            raise ValueError("superseded monthly capture, verify publication")
    dest = editions / f"{len(entries) + 1:08d}-{digest}"
    for name, data in (("manifest", manifest), ("summary", result)):
        (folder / f"{name}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    folder.rename(dest)
    receipt.update(result, status="updated" if entries else "initial", edition=dest.name)


def check(root):
    root = Path(root).resolve()
    wds.outside_repository(root)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (root / ".lock").open("a") as lock, TemporaryDirectory(dir=root) as tmp:
        flock(lock, LOCK_EX)
        receipt = dict(started_utc=_now().isoformat(), status="checking")

        def publish():
            stage = Path(tmp) / "receipt.json"
            stage.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
            stage.replace(root / "latest-check.json")

        publish()
        try:
            folder = Path(tmp) / "capture"
            folder.mkdir(mode=0o700)
            _save(root, folder, receipt)
        except Exception as exc:
            receipt.update(status="failed", error=str(exc))
            raise
        finally:
            publish()
        return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="private directory outside the repository")
    try:
        print(json.dumps(check(parser.parse_args().root), indent=2, allow_nan=False))
    except (OSError, ValueError, TypeError, KeyError, ArithmeticError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
