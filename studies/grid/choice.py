"""Choose an institution, contract and denomination under one origination budget."""
from collections import Counter
from fractions import Fraction
from itertools import product

from . import credit as c

OPTIONS = {'fiat': ('fiat',), 'btc': ('btc',), 'both': ('fiat', 'btc')}


def cases():
    for access in OPTIONS:
        for hurdle, shock, pricing in product((0, 50, 300) if access == 'both' else (0,), c.SHOCKS, c.PRICING):
            yield dict(access=access, hurdle=hurdle, shock=shock, pricing=pricing)


def holding(standard):
    return Fraction(c.PRICE_SCALE, c.prices(standard)[-1])


def run(access, hurdle, shock, pricing):
    """A single clearing budget. Receipts are held until the common terminal date."""
    choices = OPTIONS[access]
    outside_index = min(c.prices(unit)[-1] for unit in choices)
    best_cash = Fraction(c.PRICE_SCALE, outside_index)
    drought = shock == 'drought'
    budget = 24_500 if drought else 36_000
    balance = budget
    capacity = {name: value // (2 if drought else 1) for name, value in c.CAPACITY.items()}
    capacity['bank'] = 11_400 if drought else 21_000
    totals = Counter()
    assignments = []
    for b in c.BORROWERS:
        fallback = max(c.outside_value(b, unit) for unit in choices)
        viable = []
        for unit in choices:
            friction = hurdle if unit == 'btc' else 0
            for channel, designs in c.MENUS.items():
                if not c.eligible(b, channel):
                    continue
                for design in designs:
                    for quote in c.offers(b, unit, channel, design, pricing, outside_index):
                        cost = c.PRINCIPAL + quote.cost
                        if cost > min(capacity[channel], balance):
                            continue
                        excess = quote.margin
                        surplus = quote.borrower_value - friction - fallback
                        if excess >= 0 and surplus > 0:
                            viable.append((surplus, excess, unit, channel, design, quote.rate_bps, cost))
        if viable:
            _, excess, unit, channel, design, rate, cost = min(
                viable, key=lambda row: (-row[0], -row[1], *row[2:]))
            balance -= cost
            capacity[channel] -= cost
            observed = c.project(b, unit, design, rate, shock, channel)
            totals['funded_' + unit] += 1
            totals['via_' + channel] += 1
            totals['expected_excess'] += excess
            totals['actual_excess'] += ((observed.payments + observed.recovered) * holding(unit)
                                        - cost * best_cash)
            assignments.append(f'{unit}/{channel}/{design}/{rate}')
        else:
            choice = 'self' if fallback else 'none'
            totals['self_funded' if fallback else 'denied'] += 1
            observed = c.project(b, choices[0], choice, 0, shock, '')
            assignments.append(choice)
        totals['need_gap'] += observed.need_gap
        totals['defaults'] += int(observed.closure == 'default')
    return dict(funded=totals['funded_fiat'] + totals['funded_btc'],
                funded_fiat=totals['funded_fiat'], funded_btc=totals['funded_btc'],
                self_funded=totals['self_funded'], denied=totals['denied'],
                defaults=totals['defaults'], need_gap=totals['need_gap'],
                cost_with_principal=budget - balance, expected_excess=float(totals['expected_excess']),
                actual_excess=float(totals['actual_excess']), assignments=' | '.join(assignments),
                **{'via_' + k: totals['via_' + k] for k in c.MENUS})
