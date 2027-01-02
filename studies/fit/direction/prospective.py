"""Keep the first locally recorded macro estimate separate from its later observation."""
from datetime import date, datetime, timedelta, timezone
from fcntl import flock, LOCK_EX
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

from studies.fit.labour.wds import outside_repository
from studies.fit.pulse import regime
from studies.fit.signals.acquire import TORONTO


def instant(stamp):
    time = datetime.fromisoformat(stamp)
    if time.utcoffset() is None:
        raise ValueError("need a dated check with timezone")
    return time.astimezone(timezone.utc)


def local(stamp):
    return instant(stamp).astimezone(TORONTO)


def observations(feed, signals, volume, today):
    """Only the dates actually covered. GDP vintages provide both quarterly levels."""
    outcomes = {}
    monthly = feed["series"]["gdp"]
    (base_month, prior), (month, value) = monthly["points"][-2:]
    release = local(monthly["release"]).date()
    if (regime.next_month(date.fromisoformat(base_month)).isoformat() != month
            or monthly["release"] != monthly["updates"][-1]
            or not date.fromisoformat(month) < release <= today):
        raise ValueError("inconsistent monthly release")
    outcomes["monthly_advance", month[:7]] = (str(release), 100*(value/prior-1))
    prices = feed["series"]["cpi"]
    index = {d[:7]: (v, local(stamp).date()) for (d, v), stamp in
             zip(prices["points"], prices["updates"], strict=True)}
    for series, kind in (("activity", "quarter_gdp"), ("inflation", "inflation_risk")):
        for obs in signals["regime"][series]["forecasts"]:
            period, day = obs["period"], obs["release"]
            if date.fromisoformat(day) > today:
                raise ValueError("future outcome")
            result = obs["growth"] if series == "activity" else 100*int(obs["growth"] > 3)
            outcomes[kind, period] = day, result
            if series == "activity" and period.endswith("Q4") and period in volume:
                stamp, levels = volume[period]
                if stamp != day or len(levels) < 5:
                    raise ValueError("quarterly vintage mismatch")
                outcomes["survey_gdp", period] = day, 100*(levels[-1]["Y"]/levels[-5]["Y"]-1)
            if series == "inflation" and period.endswith("-12"):
                year = int(period[:4])
                keys = [f"{y}-{m}" for y in (year-1, year) for m in (10, 11, 12)]
                if all(k in index for k in keys) and max(index[k][1] for k in keys).isoformat() == day:
                    p = [index[k][0] for k in keys]
                    outcomes["survey_cpi", f"{year}Q4"] = day, 100*(sum(p[3:])/sum(p[:3])-1)
    return outcomes


def proposals(feed, signals, sources, now):
    row = signals["nowcast"]["active"]
    cond = signals["conditional"].get("latest")
    prob = None
    if cond and (cond["target"], cond["cutoff"]) == (row["target"], row["cutoff"]):
        prob = cond["probabilities"]["contraction"]
    yield ("quarter_gdp", row["target"], row["cutoff"], row["estimate"], row["stage"], prob, None)
    adv = feed.get("advance")
    if adv and adv["published"] == row["cutoff"]:
        yield ("monthly_advance", adv["period"][:7], adv["published"], adv["month_change"], None, None, None)
    cpi = signals["regime"]["inflation"]["latest"]
    yield ("inflation_risk", cpi["target"], cpi["release"], cpi["probabilities"]["pressure"]*100,
           None, None, None)
    survey = sources["sources"].get("mps")
    if survey and not survey["stale"] and not survey.get("error") and survey["latest"]:
        m = survey["latest"]
        checked = instant(survey["checked_at"])
        if (not timedelta(0) <= now-checked < timedelta(days=1)
                or instant(m["retrieved_at"]) > now):
            return
        for name in ("cpi", "gdp"):
            for target, value in m["metrics"][name].items():
                if target.endswith("Q4"):
                    yield ("survey_"+name, target, m["publication"], value, None, None, m["observation"])


def advance(old, feed, signals, sources, volume, stamp):
    now = instant(stamp)
    if old.get("as_of") and instant(old["as_of"]) > now:
        raise ValueError("time regressed")
    status = feed["groups"]["economy"]
    if (status.get("error") or not status.get("checked") or signals["errors"]
            or status["checked"] != signals["nowcast_checked"]
            or status["checked"] != signals["regime_checked"]
            or not timedelta(0) <= now-instant(status["checked"]) < timedelta(hours=24)):
        raise ValueError("economic snapshots are stale or out of sync")
    outcomes = observations(feed, signals, volume, local(stamp).date())
    calls = {c["id"]: c for c in old["calls"]}
    scored = {r["id"]: r for r in old["scores"]}
    if len(calls) != len(old["calls"]) or len(scored) != len(old["scores"]) or scored.keys()-calls.keys():
        raise ValueError("inconsistent previous records")
    excluded = {r["id"]: r for r in old.get("excluded", [])}
    if excluded.keys()-calls.keys() or excluded.keys() & scored.keys():
        raise ValueError("inconsistent exclusions")
    errors = []
    for key, c in calls.items():
        if key in scored or key in excluded:
            continue
        kind, target = c["kind"], c["target"]
        if (kind, target) not in outcomes:
            if any(k == kind and p > target for k, p in outcomes):
                excluded[key] = dict(id=key, at=stamp, reason="missed publication", edition=status["edition"])
                errors.append(f"Check the missing {kind} edition for {target}")
            continue
        day, actual = outcomes[kind, target]
        if day <= local(c["created"]).date().isoformat():
            excluded[key] = dict(id=key, at=stamp, reason="late registration", released=day,
                                 edition=status["edition"])
            errors.append(f"Excluded late {kind} call for {target}")
            continue
        result = dict(id=key, released=day, actual=actual, error=actual-c["expected"],
                      graded=stamp, edition=status["edition"])
        if kind == "inflation_risk":
            result["brier"] = (result["error"]/100)**2
        if kind == "quarter_gdp" and c["probability"] is not None:
            result["brier"] = (c["probability"] - (actual < 0))**2
        scored[key] = result
    for kind, target, day, value, stage, prob, survey in proposals(feed, signals, sources, now):
        if (date.fromisoformat(day) > local(stamp).date() or not isfinite(value)
                or any(k == kind and p >= target for k, p in outcomes)):
            continue
        identity = [kind, target, stage, survey]
        key = sha256(json.dumps(identity).encode()).hexdigest()
        calls.setdefault(key, dict(id=key, kind=kind, target=target, stage=stage, expected=value,
                                   probability=prob, survey=survey, created=stamp, source_date=day,
                                   source_id=sources["sources"]["mps"]["latest"]["id"] if survey else None,
                                   economy=status["edition"]))
    return dict(as_of=stamp, calls=list(calls.values()), scores=list(scored.values()),
                excluded=list(excluded.values()), errors=errors)


def refresh(root, feed, signals, sources, volumes, now):
    """Use the verified quarterly files already captured by the monitor, never the annual call."""
    outside_repository(root)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    manifest = root/"report.json"
    with (root/".lock").open("a") as lock:
        flock(lock, LOCK_EX)
        old = json.loads(manifest.read_bytes()) if manifest.exists() else dict(calls=[], scores=[])
        volume = {}
        for period in volumes.glob("????Q4"):
            if period.is_dir() and period.name[:4].isdigit():
                t = (int(period.name[:4])-1997)*4 + 3
                volume[period.name] = regime.extension(period, t, local(now).date(), False)
        result = advance(old, feed, signals, sources, volume, now)
        encoded = (json.dumps(result, indent=2, allow_nan=False)+"\n").encode()
        if result != old:
            with TemporaryDirectory(dir=root) as tmp:
                new = Path(tmp)/"next"
                new.write_bytes(encoded)
                new.replace(manifest)
        return result
