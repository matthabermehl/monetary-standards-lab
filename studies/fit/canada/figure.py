"""Write the historical training figure outside the repository alongside its input cache."""
import argparse
from html import escape
from pathlib import Path
from statistics import stdev

from .panel import acquire, periods, quarter, training


def figure(history):
    x, y = history["Y"], history["C"]
    if len(x) != 70 or len(y) != 70:
        raise ValueError("expected the full training window")
    dates = [quarter(d) for d in periods(count=71)[1:]]
    data = list(zip(dates, x, y, strict=True))
    split = [(q, a, b) for q, a, b in data if a*b < 0]
    spread = stdev(b-a for _, a, b in data)
    ink, muted, blue, red = "#152E36", "#445D64", "#096D79", "#AF411D"
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 758" width="1120" height="758"',
             ' role="img" aria-labelledby="title desc">',
             '<title id="title">Canadian household consumption and GDP growth</title>',
             '<desc id="desc">One point for each training quarter. The diagonal represents equal growth. '
             f'{len(split)} quarters have opposite signs.</desc>',
             '<rect width="1120" height="758" fill="#FBFAF6"/>',
             '<g font-family="Helvetica, Arial, sans-serif">']

    def text(a, b, label, size=16, color=ink, anchor="start", weight=400):
        parts.append(f'<text x="{a}" y="{b}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
                     f'font-weight="{weight}">{escape(label)}</text>')

    def line(a, b, c, d, color="#D7DFDC", width=1):
        parts.append(f'<line x1="{a}" y1="{b}" x2="{c}" y2="{d}" stroke="{color}" stroke-width="{width}"/>')

    text(54, 44, "MONETARY STANDARDS LAB      /      CANADIAN TRAINING DATA", 14, blue, weight=700)
    text(52, 91, "Where household spending and GDP diverge", 38, weight=700)
    text(54, 126, "Real growth from one quarter to the next, 1997 Q2 to 2014 Q3. Each dot represents one quarter.", 19, muted)
    text(84, 177, "Household consumption growth (%)", 16, weight=700)
    # A common scale on the two axes keeps the equal-growth line at 45 degrees.
    limit = max(2.5, max(abs(g) for g in (*x, *y)) + .1)
    scale = 225 / limit
    for tick in range(-int(limit), int(limit)+1):
        a, b = 310 + scale*tick, 422 - scale*tick
        color = "#829894" if tick == 0 else "#DBE1DE"
        line(a, 197, a, 647, color)
        line(85, b, 535, b, color)
        text(a, 668, str(tick), 14, muted, "middle")
        text(70, b+5, str(tick), 14, muted, "end")
    line(85, 647, 535, 197, ink, 2)
    text(310, 695, "Real GDP growth (%)", 16, ink, "middle", 700)
    for q, a, b in sorted(data, key=lambda r: r[1]*r[2] < 0):
        dot = red if a*b < 0 else blue
        parts.append(f'<circle cx="{310+a*scale:.2f}" cy="{422-b*scale:.2f}" r="5.6" fill="{dot}" '
                     f'stroke="#FBFAF6" stroke-width="1.1" fill-opacity=".85">'
                     f'<title>{q} · GDP {a:+.3f}% · Consumption {b:+.3f}%</title></circle>')
    line(582, 179, 582, 686)
    text(620, 214, f"{len(split)} of 70 quarters", 29, red, weight=700)
    text(620, 248, "Spending and GDP moved in opposite", 19)
    text(620, 273, "directions in the orange quarters.", 19)
    for i, (q, a, b) in enumerate(split[:6]):
        h = 317 + 30*i
        text(620, h, q.replace("-", " "), 16, muted)
        text(847, h, f"GDP {a:+.3f}%", 16, ink, "end")
        text(1062, h, f"Spending {b:+.3f}%", 16, ink, "end")
    line(620, 505, 1064, 505)
    text(620, 545, "The model stays on the diagonal", 22, ink, weight=700)
    for i, phrase in enumerate(("All goods produced in the tested simulations",
                                 "were bought by households. The growth gap",
                                 "was always zero, even with a common trend.",
                                 "In Canada the gap had a standard deviation",
                                 f"of {spread:.3f} percentage points.")):
        text(620, 580 + 24*i, phrase, 17, muted)
    line(54, 710, 1066, 710)
    text(54, 738, "Adapted from Statistics Canada, table 36-10-0431-01, November 28, 2014 vintage. Statistics Canada does not endorse this product.", 14, muted)
    return "".join(parts) + "</g></svg>\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    values = training(acquire(args.cache)[0])
    (args.cache / "growth-gap.svg").write_text(figure(values), encoding="utf-8")
