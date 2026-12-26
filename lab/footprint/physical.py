"""Conserved material stocks and reciprocal transfers in two or more regions."""

from collections import Counter
from dataclasses import dataclass

POOLS = frozenset(('raw', 'new', 'installed', 'parts', 'equipment', 'discarded', 'secondary', 'landfill'))
TRANSITIONS = frozenset((
    ('raw', 'new'), ('raw', 'parts'), ('raw', 'equipment'), ('new', 'installed'),
    ('parts', 'installed'), ('installed', 'discarded'), ('equipment', 'discarded'),
    ('discarded', 'secondary'), ('discarded', 'landfill'),
))


def natural(value, *, positive=False):
    return type(value) is int and value >= int(positive)


@dataclass(frozen=True, slots=True, order=True)
class Stock:
    region: str
    pool: str
    material: str
    grams: int

    def __post_init__(self):
        if (self.pool not in POOLS or type(self.region) is not str or not self.region.strip()
                or type(self.material) is not str or not self.material.strip() or not natural(self.grams)):
            raise ValueError('invalid physical stock')

    @property
    def key(self):
        return self.region, self.pool, self.material


@dataclass(frozen=True, slots=True)
class Move:
    key: str
    period: int
    origin: str
    destination: str
    source_pool: str
    target_pool: str
    material: str
    grams: int

    def __post_init__(self):
        source = Stock(self.origin, self.source_pool, self.material, self.grams)
        target = Stock(self.destination, self.target_pool, self.material, self.grams)
        if (type(self.key) is not str or not self.key.strip() or not natural(self.period, positive=True)
                or not natural(self.grams, positive=True) or source.key == target.key):
            raise ValueError('invalid material movement')
        if self.origin != self.destination:
            if self.source_pool != self.target_pool or self.source_pool == 'landfill':
                raise ValueError('cross-border movement must keep the item in its original stock pool')
        elif (self.source_pool, self.target_pool) not in TRANSITIONS:
            raise ValueError('invalid material lifecycle transition')


@dataclass(frozen=True, slots=True)
class RegionBalance:
    region: str
    material: str
    opening_grams: int
    imported_grams: int
    exported_grams: int
    closing_grams: int

    @property
    def gap(self):
        return self.opening_grams + self.imported_grams - self.exported_grams - self.closing_grams


@dataclass(frozen=True, slots=True)
class Materials:
    opening: tuple[Stock, ...]
    closing: tuple[Stock, ...]
    moves: tuple[Move, ...]
    balances: tuple[RegionBalance, ...]

    @property
    def waste_generated_grams(self):
        return sum(row.grams for row in self.moves
                   if row.source_pool in ('installed', 'equipment') and row.target_pool == 'discarded')

    @property
    def landfill_grams(self):
        return sum(row.grams for row in self.moves if row.target_pool == 'landfill')

    @property
    def recovered_grams(self):
        return sum(row.grams for row in self.moves
                   if row.source_pool == 'discarded' and row.target_pool == 'secondary')

    @property
    def pending_waste_grams(self):
        return sum(row.grams for row in self.closing if row.pool == 'discarded')


def balance(regions: tuple[str, ...], opening: tuple[Stock, ...], moves: tuple[Move, ...],
            *, expected: tuple[Stock, ...] = ()) -> Materials:
    """Transfer each mass once and check regional and world cross-footing."""
    if not regions or len(set(regions)) != len(regions) or any(
            type(region) is not str or not region.strip() for region in regions):
        raise ValueError('invalid physical region chart')
    if len({row.key for row in opening}) != len(opening) or len({row.key for row in expected}) != len(expected):
        raise ValueError('duplicate stock account')
    if any(row.region not in regions for row in (*opening, *expected)):
        raise ValueError('stock outside declared physical region chart')
    if len({row.key for row in moves}) != len(moves):
        raise ValueError('duplicate material movement')
    if tuple(row.period for row in moves) != tuple(sorted(row.period for row in moves)):
        raise ValueError('material movements are out of order')

    stocks = Counter({row.key: row.grams for row in opening})
    imports, exports = Counter(), Counter()
    for row in moves:
        if row.origin not in regions or row.destination not in regions:
            raise ValueError(f'{row.key}: external destination leaves trade or waste unbalanced')
        source = row.origin, row.source_pool, row.material
        target = row.destination, row.target_pool, row.material
        if stocks[source] < row.grams:
            raise ValueError(f'{row.key}: insufficient physical stock')
        stocks[source] -= row.grams
        stocks[target] += row.grams
        if row.origin != row.destination:
            imports[row.destination, row.material] += row.grams
            exports[row.origin, row.material] += row.grams
    for row in expected:
        if stocks[row.key] != row.grams:
            raise ValueError(f'independent closing stock mismatch for {row.key}')

    closing = tuple(Stock(*key, grams) for key, grams in sorted(stocks.items()) if grams)
    start, end = Counter(), Counter()
    for rows, totals in ((opening, start), (closing, end)):
        for row in rows:
            totals[row.region, row.material] += row.grams
    keys = sorted(start.keys() | end.keys() | imports.keys() | exports.keys())
    balances = tuple(RegionBalance(*key, start[key], imports[key], exports[key], end[key]) for key in keys)
    for material in {key[1] for key in keys}:
        rows = tuple(row for row in balances if row.material == material)
        if (any(row.gap for row in rows)
                or sum(row.imported_grams for row in rows) != sum(row.exported_grams for row in rows)
                or sum(row.opening_grams for row in rows) != sum(row.closing_grams for row in rows)):
            raise ValueError(f'unbalanced regional or global physical stock for {material}')
    return Materials(tuple(sorted(opening)), closing, moves, balances)
