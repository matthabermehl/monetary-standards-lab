"""Common synthetic physical input-output coefficients and spatial concordance."""

from dataclasses import dataclass

from lab.ledger import require
from lab.state import Amount


def _name(value):
    return type(value) is str and bool(value.strip())


@dataclass(frozen=True, slots=True)
class Geography:
    source: str
    region: str


@dataclass(frozen=True, slots=True)
class Recipe:
    vintage: str
    source: str
    industry: str
    inputs: tuple[Amount, ...]
    output: Amount


@dataclass(frozen=True, slots=True)
class Vintage:
    vintage_id: str
    concordance: tuple[Geography, ...]
    recipes: tuple[Recipe, ...]
    rest: str
    role: str = 'synthetic'

    def bind(self, regions):
        require(_name(self.vintage_id) and self.role == 'synthetic'
                and self.rest in regions and len(regions) >= 3, 'synthetic vintage with an explicit rest region required')
        mapping = {}
        for row in self.concordance:
            require(isinstance(row, Geography) and _name(row.source) and row.source not in mapping
                    and row.region in regions, 'invalid or ambiguous geography concordance')
            mapping[row.source] = row.region
        require(set(mapping.values()) == set(regions), 'concordance must cover every named region')
        result = {}
        used_sources = set()
        for row in self.recipes:
            require(isinstance(row, Recipe) and row.vintage == self.vintage_id and row.source in mapping
                    and _name(row.industry) and isinstance(row.inputs, tuple) and bool(row.inputs)
                    and all(isinstance(leg, Amount) and leg.unit.dimension == 'goods' and leg.ticks > 0
                            for leg in (*row.inputs, row.output))
                    and len({part.unit.code for part in row.inputs}) == len(row.inputs),
                    'invalid recipe, unit or mixed input-output vintage')
            key = mapping[row.source], row.industry
            require(key not in result, 'duplicate regional industry recipe')
            result[key] = row
            used_sources.add(row.source)
        require(used_sources == mapping.keys(), 'input-output rows and concordance coverage differ')
        return result
