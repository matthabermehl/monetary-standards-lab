"""Rebuild pre-2020 Canadian macro growth vintages from a frozen Daily inventory."""

import argparse
from calendar import month_name, monthrange
import csv
from dataclasses import asdict, dataclass, fields, replace
from datetime import date
from decimal import Decimal
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
from time import sleep

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
HOST = "https://www150.statcan.gc.ca/n1/daily-quotidien"
MIN_YEAR, MAX_YEAR = 1997, 2019
TRAIN_END = 2014
GEO = "Canada"
SAAR = "seasonally adjusted at annual rates"
PDF_TABLE = re.compile(r"^(Gross domestic product, expenditure-based|Canadian economic accounts key indicators)", re.I)
REAL_UNITS = re.compile(r"millions (?:at (\d{4}) prices|(?:of )?chained \(?(\d{4})\)?(?: dollars)?)", re.I)
# The CDN appends a request-specific script to the archived page footer.
HTML_CDN_FOOTER = re.compile(
    rb"(?m)^<script>window\.__CF\$cv\$params=[^<\r\n]*</script>(?=</body>\r?\n</html>\r?\n?\Z)"
)
QUARTER_NAMES = ("first", "second", "third", "fourth")
LABELS = {
    "gross domestic product at market prices": ("real_gdp_growth_qoq", "expenditure_gdp_at_market_prices"),
    "household final consumption expenditure": ("real_household_consumption_growth_qoq", "household_final_consumption"),
    "personal expenditure on consumer goods and services": ("real_personal_expenditure_growth_qoq", "personal_consumption_legacy"),
}
MISSING = {"", "...", "..", "…", "‥", "x", "F", "—", "–", "-"}


def quarter_index(label):
    if not re.fullmatch(r"\d{4}Q[1-4]", label):
        raise ValueError("expected YYYYQn reference quarter")
    return int(label[:4]) * 4 + int(label[-1]) - 1


def quarter_label(q):
    return f"{q // 4}Q{q % 4 + 1}"


def quarter_end(q):
    year, month = q // 4, (q % 4 + 1) * 3
    return date(year, month, monthrange(year, month)[1])


def norm(value):
    return " ".join(value.split())


@dataclass(frozen=True)
class Release:
    quarter: int
    day: date
    source_url: str
    sha256: str
    html_content_sha256: str | None

    @property
    def code(self):
        return self.day.strftime("%y%m%d")

    @property
    def is_pdf(self):
        return self.source_url.endswith(".pdf")

    @property
    def cache_name(self):
        return f"{'pdf' if self.is_pdf else 'tables'}/{self.code}-{self.source_url.rsplit('/', 1)[1]}"


def release(entry):
    q, day = quarter_index(entry["quarter"]), date.fromisoformat(entry["release_date"])
    if not MIN_YEAR <= q // 4 <= MAX_YEAR or not quarter_end(q) < day <= date(MAX_YEAR, 12, 31):
        raise ValueError("quarter or release date outside the authorised historical window")
    code = day.strftime("%y%m%d")
    pdf = f"dq{code}-eng.pdf"
    table = rf"t(?:{code}[ab]\d{{3}}|\d{{3}}[ab])-eng\.htm"
    if not re.fullmatch(rf"{re.escape(HOST)}/{code}/(?:{re.escape(pdf)}|{table})", entry["source_url"]):
        raise ValueError("expected a dated official Daily issue or its companion table")
    sha256, content_sha256 = entry["sha256"], entry.get("html_content_sha256")
    if not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise ValueError("invalid source SHA-256")
    if content_sha256 is not None and (
        entry["source_url"].endswith(".pdf") or not re.fullmatch(r"[0-9a-f]{64}", content_sha256)
    ):
        raise ValueError("invalid stable HTML checksum")
    return Release(q, day, entry["source_url"], sha256, content_sha256)


class QuarterlyTable(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []
        self.caption = ""
        self.rows = None
        self.row = None
        self.tag = None
        self.text = []
        self.span = 1
        self.in_note = False

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            if self.rows is not None:
                raise ValueError("nested Daily table")
            self.rows, self.caption = [], ""
        if self.rows is None:
            return
        if tag == "tr":
            self.row = []
        if tag in ("th", "td", "caption"):
            self.tag, self.text = tag, []
            self.span = int(dict(attrs).get("colspan", "1"))
            if not 1 <= self.span <= 12:
                raise ValueError("unsupported Daily table column span")
        if tag == "sup":
            self.in_note = True

    def handle_data(self, data):
        if self.tag and not self.in_note:
            self.text.append(data)

    def handle_endtag(self, tag):
        if self.rows is None:
            return
        if tag == "sup":
            self.in_note = False
        if tag == self.tag:
            value = norm(" ".join(self.text))
            if tag == "caption":
                self.caption = value
            else:
                self.row.extend([value] * self.span)
            self.tag = None
        if tag == "tr":
            self.rows.append(self.row)
            self.row = None
        if tag == "table":
            self.tables.append((self.caption, self.rows))
            self.rows = None


@dataclass(frozen=True)
class Table:
    volume_basis: str
    levels: dict
    rates: dict


def number(value):
    if value in MISSING:
        return None
    if not re.fullmatch(r"[+\-−]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", value):
        raise ValueError("unknown numeric format or status")
    return Decimal(value.replace(",", "").replace("−", "-"))


def volume_basis(heading):
    match = REAL_UNITS.search(heading)
    chained = re.search(r"chained \((\d{4})\) dollars", heading, re.I)
    if chained:
        return f"chained_{chained[1]}"
    if not match:
        raise ValueError("real volume units unavailable")
    return f"constant_{match[1]}" if match[1] else f"chained_{match[2]}"


def handle_quarter(name, year):
    return int(year) * 4 + QUARTER_NAMES.index(name.lower())


def expect_quarters(quarters, info):
    # Historical columns can precede the reporting window and are filtered later.
    if not quarters or quarters[-1] != info.quarter or any(
        b != a + 1 for a, b in zip(quarters, quarters[1:])
    ):
        raise ValueError(f"unverified reference quarters for {quarter_label(info.quarter)}")


def parse_html(html, info):
    document = QuarterlyTable()
    document.feed(html)
    document.close()
    candidates = [(caption, rows) for caption, rows in document.tables if
                  "real gross domestic product by expenditure account, quarterly change" in caption.lower()]
    if len(candidates) != 1:
        raise ValueError("expected one real quarterly expenditure table")
    caption, rows = candidates[0]
    if SAAR not in caption.lower():
        raise ValueError("expected seasonally adjusted real table")
    columns, units = rows[:2]
    if len(columns) != len(units):
        raise ValueError("quarter-label and unit columns disagree")
    rate_cols, volume_cols = {}, {}
    for i, (label, unit) in enumerate(zip(columns[1:], units[1:]), start=1):
        match = re.fullmatch(r"(first|second|third|fourth) quarter (\d{4})", label, re.I)
        if match is None:
            raise ValueError("unexpected Daily quarter heading")
        q = handle_quarter(*match.groups())
        if unit.lower() in {"quarter-to-quarter % change", "quarterly % change"}:
            target = rate_cols
        elif unit.lower() == "millions of dollars":
            target = volume_cols
        else:
            raise ValueError("unexpected real growth table units")
        if q in target:
            raise ValueError("duplicate quarter and unit in Daily table")
        target[q] = i
    expect_quarters(list(rate_cols), info)
    expect_quarters(list(volume_cols), info)
    by_label = {label: [] for label in list(LABELS)[:2]}
    for row in rows[2:]:
        if row and row[0].lower() in by_label:
            by_label[row[0].lower()].append(row)
    levels, rates = {}, {}
    for label, matches in by_label.items():
        if len(matches) != 1 or len(matches[0]) != len(columns):
            raise ValueError("missing, ambiguous or misaligned Daily table series")
        levels[label] = {q: number(matches[0][i]) for q, i in volume_cols.items()}
        rates[label] = {q: number(matches[0][i]) for q, i in rate_cols.items()}
    return Table(volume_basis(caption), levels, rates)


def pdf_heading(lines, info):
    for i, line in enumerate(lines):
        match = PDF_TABLE.match(line.strip())
        if not match:
            continue
        # Page headers can interrupt the body, but the column legend is adjacent.
        heading, second, third = (re.split(r"\s{2,}", x.strip()) for x in lines[i + 1:i + 4])
        quarter_positions = [(j, name) for j, name in enumerate(heading) if name.lower() in QUARTER_NAMES]
        years = [int(word[:4]) for word in third if re.fullmatch(r"\d{4}[rp]?", word)]
        is_expenditure_table = "expenditure-based" in match[1].lower()
        if not quarter_positions:
            continue
        legend = norm(" ".join(lines[i:i + 16])).lower().replace("quar- terly", "quarterly")
        if SAAR not in legend:
            continue
        if is_expenditure_table:
            # The last column compares two adjacent quarters. Its first line
            # can look like a quarter, but it is a percentage column.
            quarter_positions = [(j, name) for j, name in quarter_positions if j < len(heading) - 1]
            years = years[:len(quarter_positions)]
            rate_columns = ({info.quarter: len(heading) - 1}
                            if "%" in legend and "quarterly" in legend else {})
        elif len(heading) == 6 and "% change at quarterly rates" in legend:
            # Three compact issues from 2002 compare current and year-ago
            # volumes and print the four intervening quarter-to-quarter rates.
            quarter_positions = quarter_positions[:2]
            years = years[:2]
            rate_columns = {info.quarter - 3 + j: 2 + j for j in range(4)}
        else:
            rate_columns = {}
        if len(years) != len(quarter_positions) or any(cell.lower() != "quarter" for cell in second[:len(years)]):
            continue
        quarters = {handle_quarter(name, year): j for (j, name), year in zip(quarter_positions, years)}
        if not quarters or list(quarters)[-1] != info.quarter:
            continue
        if rate_columns and not is_expenditure_table:
            if list(quarters) != [info.quarter - 4, info.quarter]:
                raise ValueError("year-ago comparison columns are misaligned")
        else:
            expect_quarters(list(quarters), info)
        return i + 4, quarters, len(heading), rate_columns
    raise ValueError("dated PDF real expenditure table header not found")


def pdf_series(lines, label, column_count, *, own_units):
    aliases = {label}
    if label.startswith("personal expenditure"):
        aliases.update(("personal expenditure", "personal expenditures"))
    if label == "gross domestic product at market prices":
        aliases.add("gdp at market prices")
    for i, line in enumerate(lines):
        stub = re.split(r"\s{2,}", line.strip())[0].lower()
        if not stub or not any(alias.startswith(stub) for alias in aliases):
            continue
        fragments = []
        for j, candidate in enumerate(lines[i:i + 6], start=i):
            if not candidate.strip():
                break
            parts = re.split(r"\s{2,}", candidate.strip(), maxsplit=1)
            fragments.append(parts[0].lower())
            if len(parts) == 2 and len(cells := parts[1].split()) == column_count:
                description = " ".join(fragments)
                if (description in aliases
                        or own_units and description.startswith(label + " millions of chained ")):
                    return j, cells, description
                break
    raise ValueError(f"missing verified PDF row for {label}")


def parse_pdf(text, info):
    # Poppler layout coordinates retain column order and multiline stubs.
    lines = text.splitlines()
    date_phrase = f"{month_name[info.day.month]} {info.day.day}, {info.day.year}"
    if date_phrase not in norm(" ".join(lines[:30])):
        raise ValueError("PDF issue date mismatch")
    start, columns, column_count, rate_columns = pdf_heading(lines, info)
    body = lines[start:start + 260]
    unit_rows = [i for i, line in enumerate(body) if REAL_UNITS.match(line.strip().lstrip("$ "))]
    if not unit_rows:
        raise ValueError("real expenditure volume section missing")
    first_unit = unit_rows[0]
    own_units = not REAL_UNITS.fullmatch(body[first_unit].strip().lstrip("$ "))
    # In older issues the unit stands on a line of its own. In the later
    # wrapped layout it follows each series stub and the next line has values.
    if first_unit + 1 < len(body) and re.match(r"\s*dollars\s{2,}", body[first_unit + 1], re.I):
        own_units = True
    candidate_lines = body if own_units else body[first_unit + 1:]
    has_percentage_row = re.search(
        r"the second line is the (?:(?:quarter[ -]to[ -]quarter|period-to-period) )?percentage change",
        norm(" ".join(candidate_lines)), re.I,
    )
    levels, rates, bases = {}, {}, set()
    labels = (next(iter(LABELS)), next(reversed(LABELS)))
    for label in labels:
        i, cells, description = pdf_series(candidate_lines, label, column_count, own_units=own_units)
        bases.add(volume_basis(description if own_units else body[first_unit]))
        levels[label] = {q: number(cells[j]) for q, j in columns.items()}
        rates[label] = {}
        if rate_columns:
            rates[label] = {q: number(cells[j]) for q, j in rate_columns.items()}
        elif own_units and norm(candidate_lines[i + 1]).lower() == "percentage change,":
            rate_cells = re.split(r"\s{2,}", candidate_lines[i + 2].strip(), maxsplit=1)
            if len(rate_cells) != 2 or rate_cells[0].lower() != "preceding period":
                raise ValueError("expected growth compared with preceding period")
            if len(values := rate_cells[1].split()) != column_count:
                raise ValueError("misaligned preceding-period growth")
            rates[label] = {q: number(values[j]) for q, j in columns.items()}
        elif has_percentage_row:
            values = candidate_lines[i + 1].split()
            if len(values) != column_count:
                raise ValueError("misaligned key-indicator growth")
            rates[label] = {q: number(values[j]) for q, j in columns.items()}
    if len(bases) != 1:
        raise ValueError("PDF series disagree on real price basis")
    return Table(bases.pop(), levels, rates)


@dataclass(frozen=True)
class Observation:
    measure: str
    observed_period: str
    available_at: date
    vintage: date
    value: Decimal | None
    unit: str
    permitted_role: str
    first_release_date: date | None
    release_kind: str
    concept: str
    source_url: str
    transform_id: str
    status: str
    geography: str
    seasonal_basis: str
    volume_basis: str
    source_sha256: str
    older_volume: Decimal | None
    current_volume: Decimal | None
    published_qoq_percent: Decimal | None


def observations_for(info, source):
    rows = []
    for label, levels in source.levels.items():
        measure, concept = LABELS[label]
        rates = source.rates[label]
        for q in sorted(set(levels) | set(rates)):
            if q // 4 < MIN_YEAR:
                continue
            if q > info.quarter or quarter_end(q) >= info.day:
                raise ValueError("reference period after vintage boundary")
            prior, current, rate = levels.get(q - 1), levels.get(q), rates.get(q)
            if prior is not None and current is not None:
                if min(prior, current) <= 0:
                    raise ValueError("real volume levels must be positive")
                value = current / prior - 1
                if rate is not None:
                    # The source levels and printed growth both have finite precision.
                    tolerance = (Decimal("0.5") * Decimal(1).scaleb(rate.as_tuple().exponent)
                                 + (Decimal("50") / prior) * (1 + current / prior))
                    if abs(value * 100 - rate) > tolerance:
                        raise ValueError(f"publisher rate disagrees with volume ratio at {quarter_label(q)}")
                transform = "same_release_volume_ratio"
            elif rate is not None:
                value, transform = rate / 100, "published_quarter_percent"
            elif q in rates or q == info.quarter:
                value, transform = None, "unavailable"
            else:
                continue  # Earliest level has no preceding level in this issue.
            rows.append(Observation(
                measure, quarter_label(q), info.day, info.day, value, "fraction_qoq",
                "train" if q // 4 <= TRAIN_END else "development",
                None, "headline_initial_estimate" if q == info.quarter else "historical_estimate",
                concept, info.source_url, transform, "unavailable" if value is None else "observed",
                GEO, SAAR, source.volume_basis, info.sha256, prior, current, rate,
            ))
    return rows


def with_first_dates(rows):
    dated, initial = {}, {}
    for row in rows:
        key = row.measure, row.observed_period
        vintage = (*key, row.vintage)
        if vintage in dated:
            raise ValueError("duplicate released observation")
        dated[vintage] = row
        if row.release_kind == "headline_initial_estimate" and row.value is not None:
            if key in initial:
                raise ValueError("duplicate headline release")
            initial[key] = row.available_at
    return [replace(row, first_release_date=initial.get(key[:2]))
            for key, row in sorted(dated.items())]


def html_content_hash(raw):
    return hashlib.sha256(HTML_CDN_FOOTER.sub(b"", raw)).hexdigest()


def source_bytes(info, cache, *, fetch):
    path = cache / info.cache_name
    download = fetch and not path.exists()
    if download:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        result = subprocess.run([
            "curl", "--fail", "--silent", "--show-error", "--max-time", "30", "--max-filesize",
            "15000000", info.source_url,
        ], capture_output=True, check=True)
        sleep(1)
        raw = result.stdout
    else:
        raw = path.read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    canonical_match = info.html_content_sha256 and html_content_hash(raw) == info.html_content_sha256
    if actual != info.sha256 and not canonical_match:
        raise ValueError(f"SHA-256 mismatch for {info.cache_name}")
    if download:
        path.write_bytes(raw)
    return path, raw, actual


def coverage(rows):
    covered = {(row.measure, row.observed_period) for row in rows if row.value is not None}
    first = {(row.measure, row.observed_period) for row in rows if row.first_release_date is not None}
    quarters = [quarter_label(q) for q in range(MIN_YEAR * 4, (MAX_YEAR + 1) * 4)]
    return {
        "rows": len(rows),
        "series": {
            measure: {
                "first_release_quarters": [q for q in quarters if (measure, q) in first],
                "revision_only_quarters": [q for q in quarters if (measure, q) in covered - first],
                "unavailable_quarters": [q for q in quarters if (measure, q) not in covered],
            }
            for measure, _ in LABELS.values()
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True, help="Private directory outside this checkout")
    parser.add_argument("--fetch", action="store_true", help="Download missing inventory files from Statistics Canada")
    args = parser.parse_args()
    cache = args.cache.resolve()
    if cache.is_relative_to(ROOT):
        parser.error("keep the cache and observations outside the checkout")
    try:
        manifest = json.loads((HERE / "releases.json").read_text(encoding="utf-8"))
        releases = [release(entry) for entry in manifest["releases"]]
        if len({info.quarter for info in releases}) != len(releases):
            raise ValueError("duplicate inventory quarter")
        rows, captures = [], {}
        for info in releases:
            try:
                path, raw, actual_hash = source_bytes(info, cache, fetch=args.fetch)
                captures[info.cache_name] = actual_hash
                if info.is_pdf:
                    text = subprocess.run(["pdftotext", "-layout", str(path), "-"],
                                          capture_output=True, check=True).stdout.decode("utf-8")
                    source = parse_pdf(text, info)
                else:
                    source = parse_html(raw.decode("utf-8"), info)
                rows.extend(observations_for(info, source))
            except (OSError, ValueError, subprocess.CalledProcessError) as exc:
                raise ValueError(f"{quarter_label(info.quarter)} ({info.day}): {exc}") from exc
        rows = with_first_dates(rows)
        with (cache / "observations.csv").open("w", encoding="utf-8", newline="") as target:
            writer = csv.DictWriter(target, fieldnames=[field.name for field in fields(Observation)])
            writer.writeheader()
            writer.writerows(asdict(row) for row in rows)
        (cache / "coverage.json").write_text(json.dumps(coverage(rows), indent=2) + "\n", encoding="utf-8")
        (cache / "capture-sha256.json").write_text(json.dumps(captures, indent=2) + "\n", encoding="utf-8")
        print(f"Verified {len(releases)} archived issues and generated {len(rows)} dated records.")
    except (KeyError, OSError, ValueError) as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
