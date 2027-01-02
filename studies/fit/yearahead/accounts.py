"""Dated Canadian histories, year-over-year outcomes and staff comparators."""
from datetime import date
from pathlib import Path

from evidence.ingest.metadata import coordinate, unique
from studies.fit.canada import panel
from studies.fit.cpi import archive
from studies.fit.labour import wds
from studies.fit.rolling import bank, targets
from studies.fit.rolling.targets import quarter

ISSUES = range(72, 91)  # 2015Q1 to 2019Q3
SCORED = range(72, 87)  # q + 4 must be at most 2019Q3
REAL = ("Y", "C", "H", "B", "M", "X", "G", "GI")
STAFF = {"Y": "GDP", "C": "C", "H": "IRES", "B": "I", "M": "M", "X": "X",
         "G": "G", "CPI": "PCPI"}
STAFF_PROXIES = {"C": "personal_proxy", "B": "business_proxy",
                 "G": "government_proxy", "gap": "personal_proxy minus Y"}


def released(issue: str) -> str:
    """First national accounts release for the reference quarter one year ahead."""
    q = bank.quarter_index(issue) - bank.quarter_index("1997Q1")
    if q not in SCORED:
        raise ValueError("issue has no eligible year-ahead outcome")
    return targets.release(q + 4)


def _volumes(folder):
    """Replay the rolling study's verified captures, retaining levels before differencing."""
    wds.outside_repository(folder)
    ids = wds.replay(folder / "metadata", targets.metadata_requests(), targets.metadata,
                     require_timezone=True)

    def read(get):
        vintages = {}
        for v in targets.RELEASES:
            rows = get(str(v))
            periods = panel.periods(count=v + 1)
            if len(rows) != len(targets.MEMBERS):
                raise ValueError("unexpected national accounts component count")
            series = {}
            for key in targets.MEMBERS:
                spec = targets.spec(v, key)
                record = unique(rows, lambda row: row["vectorId"] == ids[v, key])
                if (record["productId"], record["coordinate"]) != (spec.table, coordinate(spec.members)):
                    raise ValueError("wrong component or national accounts vintage")
                series[key] = panel.observations(spec, record["vectorDataPoint"], periods)
            vintages[v] = [{k: values[p] for k, values in series.items()} for p in periods]
        return vintages

    return wds.replay(folder / "releases", targets.data_requests(ids), read, require_timezone=True)


def _prices(folder):
    training = archive.quarter_means(archive.read_snapshot(archive.outside_repo(folder)))
    prices = training | archive.development_quarters(folder)
    return {key.replace("-", ""): row for key, row in prices.items()}


def _history(q, panels, staff, prices):
    issue = quarter(q)
    end = bank.quarter_end(issue)
    if date.fromisoformat(targets.release(q - 1)) > end:
        raise ValueError("national accounts history not available by issue")
    history = {}
    for i in range(q):
        ref = quarter(i)
        price = prices[ref]
        if price.available_on > end:
            raise ValueError(f"{issue} CPI history not available at issue for {ref}")
        try:
            row = staff[issue][ref]
            fx, u = row["USCANPFX"], row["URATE"]
        except KeyError as exc:
            raise ValueError(f"{issue} missing staff history at {ref}") from exc
        if fx <= 0 or not 0 <= u <= 1:
            raise ValueError(f"{issue} invalid staff history at {ref}")
        values = {k: float(panels[q - 1][i][k]) for k in REAL}
        history[ref] = dict(values, CPI=float(price.level), FX=float(1 / fx), U=float(100 * u))
    return history


def _forecast(q, staff):
    snapshot = staff[quarter(q)]
    base, end = snapshot[quarter(q)], snapshot.get(quarter(q + 4), {})
    result = {}
    for k, code in STAFF.items():
        if code in base and code in end:
            if min(base[code], end[code]) <= 0:
                raise ValueError("nonpositive staff projection level")
            result[k] = float(100 * (end[code] / base[code] - 1))
    if "C" in result and "Y" in result:
        result["gap"] = result["C"] - result["Y"]
    return result


def _outcomes(panels, prices, *, fixed=False):
    observations = {}
    for q in SCORED:
        issue = quarter(q)
        snapshot = panels[ISSUES[-1] if fixed else q + 4]
        growth = targets.changes(snapshot[q], snapshot[q + 4])
        base, end = prices[issue], prices[quarter(q + 4)]
        if max(base.available_on, end.available_on) > date.fromisoformat(released(issue)):
            raise ValueError("CPI not available at national accounts release")
        observations[issue] = {k: growth[k] for k in (*REAL, "gap")}
        observations[issue]["CPI"] = float(100 * (end.level / base.level - 1))
    return observations


def load(bank_folder: Path, releases: Path, cpi: Path):
    """Return separate history, first-release outcome and staff forecast maps by issue."""
    panels = _volumes(releases)
    prices = _prices(cpi)
    staff = bank.load_levels(bank_folder)
    histories = {quarter(q): _history(q, panels, staff, prices) for q in ISSUES}
    forecasts = {quarter(q): _forecast(q, staff) for q in SCORED}
    return histories, _outcomes(panels, prices), forecasts


def revised(releases: Path, cpi: Path):
    """Sensitivity only. Fix the accounts at the November 2019 vintage and keep CPI unchanged."""
    return _outcomes(_volumes(releases), _prices(cpi), fixed=True)


def proxy_actuals(releases: Path):
    """Separate, broader first-release growth proxies for the four staff comparisons."""
    panels = _volumes(releases)
    result = {}
    for q in SCORED:
        snapshot = panels[q + 4]
        growth = targets.changes(snapshot[q], snapshot[q + 4])
        row = {k: growth[STAFF_PROXIES[k]] for k in ("C", "B", "G")}
        result[quarter(q)] = dict(row, gap=row["C"] - growth["Y"])
    return result
