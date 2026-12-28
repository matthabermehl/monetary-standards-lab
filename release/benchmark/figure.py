"""Draw the reproducible cohort figure using exact inputs and a fixed SVG layout."""

from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction

LABELS = (
    ("level", "Level"),
    ("cap", "Cap + extension"),
    ("extension_only", "Extension only"),
    ("share", "Income share"),
)


def render(arms):
    bars, values = [], []
    for index, (key, label) in enumerate(LABELS):
        y = 133 + 36 * index
        arm = arms[key]
        pct = float(Fraction(arm["mean_shortfall"]) * 100)
        width = pct * 5
        bars.extend((
            f'<text x="32" y="{y + 4}">{label}</text>',
            f'<rect x="166" y="{y - 7}" width="{width:.3f}" height="14" rx="2" fill="#126760"/>',
            f'<text x="{174 + width:.3f}" y="{y + 4}">{pct:.1f}%</text>',
        ))
        unit = Fraction(arm["unit_weight_net_baskets"])
        exact_unit = Decimal(unit.numerator) / Decimal(unit.denominator)
        discount = Decimal(str(arm["discounted_net_baskets"])).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP,
        )
        for value, digits, dot_y, color in (
            (exact_unit, 3, y - 7, "#126760"), (discount, 2, y + 7, "#9B471C"),
        ):
            x = 660 + 5.8 * float(value)
            label_value = f"{value:+.{digits}f}".replace("-", "−")
            label_x, anchor = (x - 8, "end") if -8 < value < 0 else (x + 8, "start")
            values.extend((
                f'<circle cx="{x:.3f}" cy="{dot_y}" r="4" fill="{color}"/>',
                f'<text x="{label_x:.3f}" y="{dot_y + 4}" text-anchor="{anchor}" '
                f'fill="{color}">{label_value}</text>',
            ))

    return "\n".join([
        '<svg xmlns="http://www.w3.org/2000/svg" width="820" height="330" viewBox="0 0 820 330"'
        ' role="img" aria-labelledby="title description">',
        '<title id="title">Household shortfall and investor value in a synthetic cohort</title>',
        '<desc id="description">Bars show mean unmet needs for four synthetic contracts. '
        'Dots show the investor value above custody in reference baskets at unit weights '
        'and under a one-percent quarterly discount.</desc>',
        '<rect width="820" height="330" fill="#F9FAF7"/>',
        '<g font-family="Arial, sans-serif" fill="#182B32" font-size="12">',
        '<text x="32" y="37" font-size="23" font-weight="700">Household hardship and investor value</text>',
        '<text x="32" y="57" fill="#475960">Synthetic fixed-price cohort · 3 eligible households · 60 quarters</text>',
        '<path d="M408 78V266" stroke="#CBD4D2"/>',
        '<text x="32" y="90" font-size="15" font-weight="700">Essential shortfall</text>',
        '<text x="32" y="108" fill="#475960">Mean share of weighted needs unmet</text>',
        '<text x="438" y="90" font-size="15" font-weight="700">Investor flows above custody</text>',
        '<text x="438" y="108" fill="#475960">Net reference baskets across the term</text>',
        '<path d="M166 122V260M216 122V260M266 122V260M316 122V260" stroke="#DFE5E1"/>',
        '<path d="M515 122V260M573 122V260M718 122V260" stroke="#DFE5E1"/>',
        '<path d="M660 122V260" stroke="#7A898A" stroke-dasharray="3 2"/>',
        *bars,
        *values,
        '<text x="166" y="279" text-anchor="middle">0%</text>',
        '<text x="216" y="279" text-anchor="middle">10%</text>',
        '<text x="266" y="279" text-anchor="middle">20%</text>',
        '<text x="316" y="279" text-anchor="middle">30%</text>',
        '<text x="515" y="279" text-anchor="middle">−25</text>',
        '<text x="573" y="279" text-anchor="middle">−15</text>',
        '<text x="660" y="279" text-anchor="middle">0</text>',
        '<text x="718" y="279" text-anchor="middle">+10</text>',
        '<circle cx="443" cy="302" r="4" fill="#126760"/>',
        '<text x="453" y="306">Unit real weights</text>',
        '<circle cx="580" cy="302" r="4" fill="#9B471C"/>',
        '<text x="590" y="306">1% quarterly discount sensitivity</text>',
        '</g>',
        '</svg>',
        '',
    ])
