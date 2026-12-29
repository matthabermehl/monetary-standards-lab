"""Direct transfer and term-pool controls for deposit creation."""
from .liquidity import funded_transfer as run  # noqa: F401


def cases():
    for method in ('direct', 'term_pool'):
        for demand in (7, 10, 12.5, 18, 40):
            yield dict(method=method, demand=demand)
