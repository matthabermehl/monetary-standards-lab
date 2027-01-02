"""Quarter-end external indicators and first Canadian growth releases. Diagnostic only."""
import argparse
import csv
from datetime import date, datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from statistics import fmean
import subprocess
from xml.etree import ElementTree
from zipfile import ZipFile

import numpy as np

from studies.fit.labour import wds
from studies.fit.rolling import bank, targets
from studies.fit.rolling.targets import quarter
from studies.fit.signals import acquire

FED = "https://www.philadelphiafed.org/-/media/FRBP/Assets/Surveys-And-Data/real-time-data/data-files/xlsx/"
US = {"gdp": "routput", "imports": "rimp"}
SPOTS = {"fx": "DEXCAUS", "oil": "DCOILWTICO"}
PRICES = {"fx": "EXCAUS", "oil": "MCOILWTICO"}
SOURCES = {code + "MvQd.xlsx": FED + code + "MvQd.xlsx" for code in US.values()} | {
    code + ".csv": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + code for code in (*PRICES.values(), *SPOTS.values())}
MODELS = {"mean": (), "domestic": ("lag",), "gdp": ("lag", "gdp"),
          "imports": ("lag", "imports"), "us": ("lag", "gdp", "imports"),
          "fx": ("lag", "fx"), "oil": ("lag", "oil"),
          "prices": ("lag", "fx", "oil"), "all": ("lag", "gdp", "imports", "fx", "oil")}


def manifest(root):
    return {k: dict(url=v, sha256=sha256((root / k).read_bytes()).hexdigest()) for k, v in SOURCES.items()}


def seal(root):
    with (root / "sources.json").open("x") as f:
        json.dump(dict(captured=datetime.now(timezone.utc).isoformat(), files=manifest(root)), f, indent=2)


def verify(root):
    if json.loads((root / "sources.json").read_text())["files"] != manifest(root):
        raise ValueError("changed external archive")


def capture(root):
    wds.outside_repository(root)
    root.mkdir(parents=True)
    for name, url in SOURCES.items():
        subprocess.run(["curl", "-fsSL", "--max-time", "90", "--retry", "2", "-o", root / name, url],
                       check=True)
    seal(root)


def workbook(path, code):
    """Read quarter-end vintage columns by their cell references, including gaps."""
    with ZipFile(path) as z:
        strings = ["".join(s.itertext()).strip() for s in ElementTree.fromstring(z.read("xl/sharedStrings.xml"))]
        by_col, panel = {}, {}
        for _, row in ElementTree.iterparse(z.open("xl/worksheets/sheet1.xml")):
            if not row.tag.endswith("}row") or not len(row):
                continue
            cells = {}
            for cell in row:
                col = cell.get("r").rstrip("0123456789")
                value = cell.findtext("{*}v")
                if value is not None:
                    cells[col] = strings[int(value)] if cell.get("t") == "s" else value
            row.clear()
            label = cells.pop("A")
            if label == "DATE":
                for col, name in cells.items():
                    found = re.fullmatch(code.upper() + r"(\d\d)M(3|6|9|12)", name)
                    if found:
                        y, m = map(int, found.groups())
                        vintage = f"{1900 + y if y >= 65 else 2000 + y}-{m:02d}"
                        if vintage in panel:
                            raise ValueError("duplicate US vintage")
                        by_col[col], panel[vintage] = vintage, {}
                continue
            y, q = label.split(":Q")
            t = 4 * (int(y) - 1997) + int(q) - 1
            for col, vintage in by_col.items():
                value = cells.get(col)
                if value not in (None, "#N/A"):
                    if t in panel[vintage] or not 0 < float(value) < math.inf:
                        raise ValueError("invalid US level")
                    panel[vintage][t] = float(value)
    return panel


def series(path, code):
    data = {}
    with path.open() as f:
        rows = csv.reader(f)
        if next(rows) != ["observation_date", code]:
            raise ValueError("unexpected price series")
        for day, value in rows:
            if value:
                d = date.fromisoformat(day)
                # WTI has had a negative daily settlement.
                if d in data or not math.isfinite(float(value)) or (code != "DCOILWTICO" and float(value) <= 0):
                    raise ValueError("invalid price")
                data[d] = float(value)
    return data


def market(data, q):
    def pair(t):
        y, m = 1997 + t // 4, 3 * (t % 4) + 1
        days = [date(y, month, 1) for month in (m, m+1)]
        if not all(d in data for d in days):
            raise ValueError(f"incomplete market window {quarter(t)}")
        return fmean(data[d] for d in days), max(days).isoformat()[:7]
    current, last = pair(q)
    previous, _ = pair(q-1)
    return dict(last=last, average=current, previous=previous, growth=100*(current/previous-1))


def us(panels, q):
    vintage = bank.quarter_end(quarter(q)).isoformat()[:7]
    if not all(vintage in panel for panel in panels.values()):
        raise ValueError(f"missing US vintage {vintage}")
    for t in (q-1, q-2):
        if all({t, t-1} <= p[vintage].keys() for p in panels.values()):
            return dict(vintage=vintage, reference=quarter(t), **{
                k: 100*(p[vintage][t]/p[vintage][t-1]-1) for k, p in panels.items()})
    raise ValueError(f"missing US observations {vintage}")


def indicators(root, end):
    verify(root)
    panels = {k: workbook(root / (code+"MvQd.xlsx"), code) for k, code in US.items()}
    monthly = {k: series(root / (code+".csv"), code) for k, code in PRICES.items()}
    out = {}
    for q in range(5, end+1):
        prices = {k: market(data, q) for k, data in monthly.items()}
        out[q] = us(panels, q) | {k: p["growth"] for k, p in prices.items()} | {"windows": prices}
    cutoff = bank.quarter_end(quarter(end))
    spots = {}
    for k, code in SPOTS.items():
        data = series(root / (code+".csv"), code)
        day = max(d for d in data if d <= cutoff)
        spots[k] = dict(day=day.isoformat(), value=data[day])
    return out, spots


def design(lag, row, keys):
    values = dict(row, lag=lag)
    return [1.] + [values[k] for k in keys]


def fit(history, indicators):
    # All labels and domestic lags from the one edition already available at the first issue.
    train = range(5, 71)
    y = [history[q+1] for q in train]
    return {name: np.linalg.lstsq([design(history[q-1], indicators[q], keys) for q in train],
                                  y, rcond=None)[0].tolist() for name, keys in MODELS.items()}


def score(rows, model):
    pairs = [(r["predictions"][model], r["actual"], r["lag"]) for r in rows]
    errors = [p-a for p, a, _ in pairs]
    mae = fmean(map(abs, errors))
    return dict(n=len(rows), mae=mae, bias=fmean(errors), rmse=math.sqrt(fmean(e**2 for e in errors)),
                sign=sum(p*a > 0 for p, a, _ in pairs), change=sum((p-lag)*(a-lag) > 0 for p, a, lag in pairs),
                declines=sum(a < 0 for _, a, _ in pairs), detected=sum(p < 0 and a < 0 for p, a, _ in pairs),
                false_alarms=sum(p < 0 and a >= 0 for p, a, _ in pairs),
                wins=sum(abs(r["predictions"][model]-r["actual"]) < abs(r["predictions"]["domestic"]-r["actual"])
                         for r in rows))


def canadian(early, volumes, end):
    history = targets.load(early)
    reported = {t: dict(history[t][t], release=targets.release(t)) for t in targets.RELEASES}
    for q in range(92, end+1):
        snap = acquire.replay_volumes(volumes / quarter(q))
        if snap["issue"] != quarter(q):
            raise ValueError("wrong Canadian vintage")
        h = snap["history"]
        reported[q-1] = dict(release=snap["release"], **{
            k: 100*(h[quarter(q-1)][k]/h[quarter(q-2)][k]-1) for k in ("Y", "X")})
    return history[71], reported


def evaluate(training, reported, x, k, end):
    coef = fit({t: v[k] for t, v in training.items()}, x)
    def call(q):
        lag = reported[q-1][k]
        pred = {name: float(np.dot(beta, design(lag, x[q], MODELS[name]))) for name, beta in coef.items()}
        return dict(issue=quarter(q), target=quarter(q+1), release=reported[q-1]["release"],
                    lag=lag, predictions=pred | {"persistence": lag})
    rows = [call(q) | dict(actual=reported[q+1][k], first=reported[q+1]["release"]) for q in range(72, 115)]
    windows = {"all": rows, "omit_2020_21": [r for r in rows if not "2020" <= r["target"] < "2022"],
               "pre": [r for r in rows if r["target"] < "2020"],
               "stress": [r for r in rows if "2020" <= r["target"] < "2022"],
               "later": [r for r in rows if r["target"] >= "2022"]}
    scores = {name: {m: score(sample, m) for m in rows[0]["predictions"]} for name, sample in windows.items()}
    return dict(coefficients=coef, scores=scores, rows=rows, latest=call(end))


def report(root, early, volumes, latest):
    end = bank.quarter_index(latest) - bank.quarter_index("1997Q1")
    if end < 116 or bank.quarter_end(latest) > acquire._today():
        raise ValueError("expected completed quarter from 2026Q1")
    x, spots = indicators(root, end)
    training, reported = canadian(early, volumes, end)
    return dict(latest=latest, spots=spots, indicators={quarter(t): row for t, row in x.items()},
                **{k: evaluate(training, reported, x, k, end) for k in ("Y", "X")})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("capture", "replay"))
    p.add_argument("archive", type=Path)
    p.add_argument("early", type=Path)
    p.add_argument("volumes", type=Path)
    p.add_argument("--latest", default="2026Q4")
    a = p.parse_args()
    if a.action == "capture":
        capture(a.archive)
    print(json.dumps(report(a.archive, a.early, a.volumes, a.latest), indent=2, allow_nan=False))
