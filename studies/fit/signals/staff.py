"""Bank of Canada vintage GDP forecasts and five-step controls before and during the crisis."""
import argparse
from datetime import date, datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import sleep

import numpy as np

from studies.fit.labour.wds import outside_repository
from studies.fit.rolling.bank import URL, period, quarter_end, quarter_index, quarters
from studies.fit.yearahead.model import predict

ISSUES = quarters("2002Q1", "2009Q4")
METHODS = ("staff", "fixed", "persist", "mean", "recent", "own", "ar")


def request(issue):
    if issue not in ISSUES:
        raise ValueError("outside staff comparison")
    target = period(quarter_index(issue) + 4)
    return f"{URL}SWP-GDP{issue}/json?start_date=1997-01-01&end_date={quarter_end(target)}"


def read(raw, issue):
    """Read one vintage. No projections enter the historical controls."""
    request(issue)
    payload = json.loads(raw)
    code = f"SWP-GDP{issue}"
    details = payload["seriesDetail"]
    if (set(details) != {code} or details[code]["dateFormat"] != "quarterly"
            or details[code]["label"] != f"GDP - Staff Projection {issue}"):
        raise ValueError(f"{issue}: wrong staff series")
    target = period(quarter_index(issue) + 4)
    refs = quarters("1997Q1", target)
    rows = payload["observations"]
    if [r["d"] for r in rows] != [quarter_end(ref).isoformat() for ref in refs]:
        raise ValueError(f"{issue}: incomplete or unbounded vintage")
    levels = np.array([r.get(code, {}).get("v") for r in rows], dtype=float)
    if not np.isfinite(levels).all() or min(levels) <= 0:
        raise ValueError(f"{issue}: invalid real GDP")
    history = levels[:-5]
    growth = 100 * (history[4:] / history[:-4] - 1)
    controls = {name: predict(growth[:, None], "Y", name) for name in METHODS[2:]}
    return dict(issue=issue, issue_end=str(quarter_end(issue)), target=target,
                history=dict(zip(refs[:-5], history.tolist(), strict=True)),
                staff=float(100 * (levels[-1] / levels[-5] - 1)), fixed=2., **controls)


def _receipt(issue, raw):
    return dict(url=request(issue), sha256=sha256(raw).hexdigest(), bytes=len(raw))


def capture(folder):
    outside_repository(folder)
    if folder.exists():
        raise FileExistsError(folder)
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp) / "capture"
        stage.mkdir(mode=0o700)
        manifest = {}
        for issue in ISSUES:
            raw = subprocess.check_output(["curl", "-fsSL", "--max-time", "30", "--retry", "2",
                                           "--max-filesize", "250000", request(issue)])
            read(raw, issue)
            (stage / f"{issue}.json").write_bytes(raw)
            manifest[issue] = dict(**_receipt(issue, raw),
                                   retrieved_utc=datetime.now(timezone.utc).isoformat())
            sleep(.25)
        (stage / "capture.json").write_text(json.dumps(manifest, indent=2) + "\n")
        stage.rename(folder)


def load(folder):
    outside_repository(folder)
    manifest = json.loads((folder / "capture.json").read_text())
    if set(manifest) != set(ISSUES):
        raise ValueError("incorrect vintage set")
    panel = {}
    for issue in ISSUES:
        raw = (folder / f"{issue}.json").read_bytes()
        entry = manifest[issue]
        if (any(entry.get(k) != v for k, v in _receipt(issue, raw).items())
                or datetime.fromisoformat(entry["retrieved_utc"]).utcoffset() is None):
            raise ValueError(f"{issue}: changed capture identity")
        panel[issue] = read(raw, issue)
    return panel


def _metrics(rows):
    from studies.fit.yearahead.diagnostics import direction, changes
    from studies.fit.yearahead.replay import point_metrics

    actual = [r["actual"] for r in rows]
    reference = [r["persist"] for r in rows]
    targets = [r["target"] for r in rows]
    summary = {}
    for name in METHODS:
        points = [r[name] for r in rows]
        summary[name] = dict(**point_metrics(list(zip(points, actual))),
                             direction=direction(points, actual, reference),
                             adjacent=changes(points, actual, targets))
    return summary


def score(panel, outcomes):
    """Only after forecasts exist, attach same-release outcomes and audit previous growth."""
    if set(panel) != set(ISSUES):
        raise ValueError("missing or additional staff vintage")
    rows = []
    for issue in ISSUES:
        row = {k: v for k, v in panel[issue].items() if k != "history"}
        prev = period(quarter_index(issue) - 1)
        if row["issue"] != issue or row["target"] != period(quarter_index(issue) + 4):
            raise ValueError("mismatched staff horizon")
        release, actual = outcomes[row["target"]]
        if date.fromisoformat(release) <= quarter_end(row["target"]):
            raise ValueError("premature release")
        if prev in outcomes:
            published, latest = outcomes[prev]
            if not quarter_end(prev) < date.fromisoformat(published) <= quarter_end(issue):
                raise ValueError("misdated previous release")
            row.update(source_date=published, latest_daily=latest, difference=row["persist"] - latest)
        rows.append(dict(row, release=release, actual=actual))
    scores = {label: _metrics(subset) for label, subset in (
        ("earlier", [r for r in rows if r["issue"] < "2007Q1"]),
        ("crisis", [r for r in rows if r["issue"] >= "2007Q1"]),
        ("all", rows),
    ) if subset}
    return rows, scores


if __name__ == "__main__":
    from studies.fit.signals import crisis

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("daily", type=Path)
    parser.add_argument("--fetch", action="store_true", help="collect original staff vintages")
    args = parser.parse_args()
    if args.fetch:
        capture(args.cache)
    rows, scores = score(load(args.cache), crisis.load(args.daily))
    for name, data in (("rows", rows), ("scores", scores)):
        (args.cache / f"{name}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")
    for block, methods in scores.items():
        for name, values in methods.items():
            print(f"{block} {name} MAE {values['mae']:.3f}, declines {values['caught']}/{values['declines']}")
